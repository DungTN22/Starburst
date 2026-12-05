"""Fair Apples-to-Apples Ablation for Module J (Codex Peer-Review Tier 2).

Isolates the pure gain of Pull-on-Free from checkpoint-resume on the EXACT same
simulator cohort, placement, non-preemptible mask, and billing:
  1. tweedie_no_pull      : Same Tweedie Round-1 wait + cost gate, Pull DISABLED.
  2. star_wait_ckpt_resume: Star-Wait Round-2 waiting queue UPGRADED to checkpoint-resume
                            (keeps 15-min cloud progress; same VM/boot/overhead billing).
  3. pull_tweedie_15m     : Pull-on-Free + Tweedie (100% causal; read from j_pull_migration_full.csv).
  4. oracle_pull_15m      : Pull-on-Free with ground-truth runtime t_j (upper bound with Pull).

Also reports p90_jct_hr at +2% / +5% JCT for tail-latency accountability.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.eval_utils import evaluate_envelope_under_cap, evaluate_val_frozen_policy  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR, RESULTS_DIR  # noqa: E402
from core.sim_runner import align_predictions_by_id, build_jobs_from_df, round_vm_gpus  # noqa: E402
from experiments.run_experiments import WARMUP_JOBS  # noqa: E402
from experiments.run_pull_migration_proto import run_pull_on_free_sim  # noqa: E402
from skyburst import Cluster, Job, utils  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def run_star_wait_ckpt_resume_sim(
    jobs: List[Job],
    cluster_size: int = 64,
    beta: float = 0.25,
    probe_hr: float = 0.25,
    preempt_overhead_hr: float = 0.0,
    preempt_overhead_per_gpu_hr: float = 0.0,
    cloud_boot_delay_hr: float = 0.0,
    vm_discrete_rounding: bool = False,
    non_preemptible_mask: Optional[np.ndarray] = None,
    warmup_jobs: int = 1000,
    gpus_per_node: int = 8,
    cpus_per_node: int = 48,
) -> Dict[str, Any]:
    """Star-Wait Round-2 waiting queue upgraded to checkpoint-resume semantics.

    Matches run_pull_on_free_sim's exact cohort, placement, VM rounding, boot delay,
    and transfer overhead billing, differing ONLY in using Star-Wait's Round-2
    on-premises waiting queue instead of waiting until GPUs are free on-prem.
    """
    sort_func = utils.generate_sorting_function("fifo")
    jobs = copy.deepcopy(jobs)
    n_jobs_init = len(jobs)
    np_mask = np.asarray(non_preemptible_mask, dtype=bool) if non_preemptible_mask is not None else None
    boot_hr = max(0.0, float(cloud_boot_delay_hr))

    for pos, j in enumerate(jobs):
        idx_l = j.idx if 0 <= j.idx < n_jobs_init else pos
        j.orig_arrival = float(j.arrival)
        j.orig_runtime = float(j.runtime)
        j.non_preemptible = bool(np_mask[idx_l]) if np_mask is not None else False
        j.round2 = False
        j.cloud_billed_cost = 0.0
        j.real_jct_hr = j.orig_runtime

    cluster = Cluster(
        num_nodes=int(cluster_size),
        num_gpus_per_node=int(gpus_per_node),
        num_cpus_per_node=int(cpus_per_node),
        backfill=False,
        binpack="first-fit",
    )

    def _cloud_rate(cj: Job) -> float:
        g_eff = round_vm_gpus(cj.resources["GPUs"]) if vm_discrete_rounding else cj.resources["GPUs"]
        return float(g_eff + cj.resources["CPUs"] / 53.0)

    def _ovh(cj: Job) -> float:
        return max(0.0, float(preempt_overhead_hr) + float(preempt_overhead_per_gpu_hr) * cj.resources["GPUs"])

    # Event list: initial arrivals + Round-2 arrivals injected after 15-min probe
    import heapq
    ev_heap: List[tuple] = []
    seq = 0
    for j in jobs:
        heapq.heappush(ev_heap, (float(j.arrival), seq, j))
        seq += 1

    queue: List[Job] = []
    finished_jobs: List[Job] = []

    def _process_queue(t_now: float) -> None:
        nonlocal queue
        if not queue:
            return
        remaining: List[Job] = []
        for qj in queue:
            w_end = float(qj.deadline) - float(qj.runtime)
            if w_end <= t_now + 1e-12:
                # Round-2 wait expired -> spill remaining work back to cloud (2nd boot!)
                rem_rt = max(0.0, float(qj.orig_runtime) - float(probe_hr))
                ovh_h = _ovh(qj)
                qj.cloud_billed_cost += _cloud_rate(qj) * (rem_rt + boot_hr)
                qj.real_jct_hr = (w_end - float(qj.orig_arrival)) + boot_hr + rem_rt + ovh_h
                finished_jobs.append(qj)
            else:
                remaining.append(qj)
        queue = remaining
        if not queue:
            return
        queue.sort(key=sort_func)
        kept: List[Job] = []
        for qj in queue:
            can_fit, _ = cluster.try_fit_v2(t_now, qj)
            if can_fit:
                # Resumes remaining work locally + restore overhead
                qj.real_jct_hr = (t_now - float(qj.orig_arrival)) + float(qj.runtime)
                finished_jobs.append(qj)
            else:
                kept.append(qj)
        queue = kept

    while ev_heap or queue or cluster.active_jobs:
        next_ev_t = ev_heap[0][0] if ev_heap else float("inf")
        next_comp_t = min((aj.start + aj.runtime for aj in cluster.active_jobs.values()), default=float("inf"))
        next_exp_t = min((float(q.deadline) - float(q.runtime) for q in queue), default=float("inf"))
        t_next = min(next_ev_t, next_comp_t, next_exp_t)
        if t_next == float("inf"):
            break

        if cluster.active_jobs and next_comp_t <= t_next + 1e-12:
            cluster.try_clear(next_comp_t)
            _process_queue(next_comp_t)
            continue

        if next_exp_t <= t_next + 1e-12 and next_exp_t < next_ev_t - 1e-12:
            _process_queue(next_exp_t)
            continue

        arr_t, _, j = heapq.heappop(ev_heap)
        if cluster.active_jobs:
            cluster.try_clear(arr_t)
        _process_queue(arr_t)

        if not j.round2:
            # Round 1: try local immediately (w1=0)
            can_fit, _ = cluster.try_fit_v2(arr_t, j)
            if can_fit:
                j.real_jct_hr = j.orig_runtime
                finished_jobs.append(j)
            else:
                # Spill to cloud: run probe
                rate = _cloud_rate(j)
                if j.orig_runtime <= probe_hr + 1e-12 or j.non_preemptible:
                    j.cloud_billed_cost = rate * (j.orig_runtime + boot_hr)
                    j.real_jct_hr = j.orig_runtime + boot_hr
                    finished_jobs.append(j)
                else:
                    # Preempt after probe_hr into Round-2 waiting queue (checkpoint-resume!)
                    ovh_h = _ovh(j)
                    w2 = 3.0 * max(0.0, float(beta) * float(j.resources["GPUs"]) - probe_hr)
                    j.cloud_billed_cost = rate * (probe_hr + boot_hr + ovh_h)
                    if w2 <= 1e-12:
                        # No Round-2 wait -> finish remaining on cloud (no 2nd boot needed, stays on cloud)
                        j.cloud_billed_cost = rate * (j.orig_runtime + boot_hr)
                        j.real_jct_hr = j.orig_runtime + boot_hr
                        finished_jobs.append(j)
                    else:
                        j.round2 = True
                        rem_rt = max(0.0, j.orig_runtime - probe_hr)
                        j.runtime = rem_rt + ovh_h
                        r2_arr = arr_t + boot_hr + probe_hr + ovh_h
                        j.arrival = r2_arr
                        j.deadline = r2_arr + w2 + j.runtime
                        heapq.heappush(ev_heap, (r2_arr, seq, j))
                        seq += 1
        else:
            # Round 2 arrival: try local immediately, else enter Round-2 waiting queue
            can_fit, _ = cluster.try_fit_v2(arr_t, j)
            if can_fit:
                j.real_jct_hr = (arr_t - float(j.orig_arrival)) + float(j.runtime)
                finished_jobs.append(j)
            else:
                queue.append(j)
                _process_queue(arr_t)

    scored = [fj for fj in finished_jobs if warmup_jobs <= fj.idx < (n_jobs_init - warmup_jobs)]
    jcts = np.array([fj.real_jct_hr for fj in scored], dtype=float)
    return {
        "total_cloud_cost": float(sum(fj.cloud_billed_cost for fj in scored)),
        "avg_jct_hr": float(np.mean(jcts)),
        "p90_jct_hr": float(np.percentile(jcts, 90)),
        "n_scored": len(scored),
    }


def _worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    kind = task["kind"]
    if kind == "star_wait_ckpt":
        res = run_star_wait_ckpt_resume_sim(
            jobs=jobs,
            cluster_size=int(task["cluster_size"]),
            beta=float(task["factor"]),
            probe_hr=0.25,
            preempt_overhead_hr=float(task.get("ovh_base_hr", 0.0)),
            preempt_overhead_per_gpu_hr=float(task.get("ovh_gpu_hr", 0.0)),
            cloud_boot_delay_hr=float(task.get("boot_hr", 0.0)),
            vm_discrete_rounding=bool(task.get("vm_round", False)),
            non_preemptible_mask=task.get("np_mask"),
            warmup_jobs=WARMUP_JOBS,
        )
    else:
        res = run_pull_on_free_sim(
            jobs=jobs,
            cluster_size=int(task["cluster_size"]),
            init_alpha=float(task["init_alpha"]),
            cost_gate_threshold=float(task.get("cost_gate", 0.0)),
            min_cloud_age_hr=float(task["min_age_hr"]),
            pull_priority=str(task["pull_prio"]),
            preempt_overhead_hr=float(task.get("ovh_base_hr", 0.0)),
            preempt_overhead_per_gpu_hr=float(task.get("ovh_gpu_hr", 0.0)),
            cloud_boot_delay_hr=float(task.get("boot_hr", 0.0)),
            vm_discrete_rounding=bool(task.get("vm_round", False)),
            non_preemptible_mask=task.get("np_mask"),
            warmup_jobs=WARMUP_JOBS,
        )
    return {**task["meta"], "factor": float(task["factor"]), **res}


def main() -> None:
    t0 = time.perf_counter()
    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale_h = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    tw_gate_h = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])
    ph_proto = json.loads((RESULTS_DIR / "philly_protocol.json").read_text(encoding="utf-8"))
    tw_gate_p = float(ph_proto["best_selective_cfg"]["catboost_tweedie"]["tau"])

    h_val_path = HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv"
    h_test_path = HELIOS_SPLITS_DIR / "test" / "cluster_log.csv"
    p_val_path = RESULTS_DIR / "philly_val_raw.csv"
    p_test_path = RESULTS_DIR / "philly_test_raw.csv"

    h_val_raw, h_test_raw = pd.read_csv(h_val_path), pd.read_csv(h_test_path)
    p_val_raw, p_test_raw = pd.read_csv(p_val_path), pd.read_csv(p_test_path)

    h_tw_v = align_predictions_by_id(h_val_raw, pd.read_csv(RESULTS_DIR / "val_predictions.csv"), "pred_catboost_tweedie_hr")
    h_tw_t = align_predictions_by_id(h_test_raw, pd.read_csv(RESULTS_DIR / "test_predictions.csv"), "pred_catboost_tweedie_hr")
    p_tw_v = align_predictions_by_id(p_val_raw, pd.read_csv(RESULTS_DIR / "philly_val_predictions.csv"), "pred_catboost_tweedie_hr")
    p_tw_t = align_predictions_by_id(p_test_raw, pd.read_csv(RESULTS_DIR / "philly_test_predictions.csv"), "pred_catboost_tweedie_hr")

    h_true_v = align_predictions_by_id(h_val_raw, pd.read_csv(RESULTS_DIR / "val_predictions.csv"), "true_runtime_hr")
    h_true_t = align_predictions_by_id(h_test_raw, pd.read_csv(RESULTS_DIR / "test_predictions.csv"), "true_runtime_hr")
    p_true_v = align_predictions_by_id(p_val_raw, pd.read_csv(RESULTS_DIR / "philly_val_predictions.csv"), "true_runtime_hr")
    p_true_t = align_predictions_by_id(p_test_raw, pd.read_csv(RESULTS_DIR / "philly_test_predictions.csv"), "true_runtime_hr")

    rng_m = np.random.default_rng(42)
    h_corr_np = (h_test_raw["gpu_num"].to_numpy() >= 4) | (h_test_raw["node_num"].to_numpy() > 1) | ((h_test_raw["gpu_num"].to_numpy() == 2) & (rng_m.random(len(h_test_raw)) < 0.45))

    alpha_grid = [0.0, 0.003, 0.01, 0.02, 0.04, 0.08, 0.16, 0.32, 0.64]
    beta_grid = [0.05, 0.10, 0.20, 0.35, 0.60, 1.0, 1.8, 3.0]
    tasks: List[Dict[str, Any]] = []

    h_regimes_val = [("ideal", 0.0, 0.0, 0.0, False, None), ("vm_boot2m_ovh2m1m", 2/60, 1/60, 2/60, True, None)]
    h_regimes_test = h_regimes_val + [("corr34_boot2m_ovh2m1m", 2/60, 1/60, 2/60, True, h_corr_np)]

    for sp, tag, path, pred, tru, rlist in [
        ("val", "h_val", str(h_val_path), h_tw_v, h_true_v, h_regimes_val),
        ("test", "h_test", str(h_test_path), h_tw_t, h_true_t, h_regimes_test),
    ]:
        for rname, ovh_b, ovh_g, boot_h, vm_r, npm in rlist:
            kw = {"cluster_size": 64, "ovh_base_hr": ovh_b, "ovh_gpu_hr": ovh_g, "boot_hr": boot_h, "vm_round": vm_r, "np_mask": npm}
            mbase = {"trace": "helios", "split": sp, "regime": rname}
            for b in beta_grid:
                tasks.append({"kind": "star_wait_ckpt", "df_tag": tag, "df_path": path, "factor": b, **kw, "meta": {**mbase, "policy": "star_wait_ckpt_resume"}})
            for a in alpha_grid:
                tasks.append({"kind": "pull", "df_tag": tag, "df_path": path, "init_alpha": float(a * tw_scale_h), "cost_gate": tw_gate_h, "min_age_hr": 1e9, "pull_prio": "gpu", "factor": float(a * tw_scale_h), "pred_arr": pred, **kw, "meta": {**mbase, "policy": "tweedie_no_pull"}})
                tasks.append({"kind": "pull", "df_tag": tag, "df_path": path, "init_alpha": float(a), "cost_gate": 0.0, "min_age_hr": 0.25, "pull_prio": "pred_rem_cost", "factor": float(a), "pred_arr": tru, **kw, "meta": {**mbase, "policy": "oracle_pull_15m"}})

    p_regimes = [("ideal", 0.0, 0.0, 0.0, False, None), ("vm_boot2m_ovh2m1m", 2/60, 1/60, 2/60, True, None)]
    for sp, tag, path, pred, tru in [("val", "p_val", str(p_val_path), p_tw_v, p_true_v), ("test", "p_test", str(p_test_path), p_tw_t, p_true_t)]:
        for rname, ovh_b, ovh_g, boot_h, vm_r, npm in p_regimes:
            kw = {"cluster_size": 36, "ovh_base_hr": ovh_b, "ovh_gpu_hr": ovh_g, "boot_hr": boot_h, "vm_round": vm_r, "np_mask": npm}
            mbase = {"trace": "philly", "split": sp, "regime": rname}
            for b in beta_grid:
                tasks.append({"kind": "star_wait_ckpt", "df_tag": tag, "df_path": path, "factor": b, **kw, "meta": {**mbase, "policy": "star_wait_ckpt_resume"}})
            for a in alpha_grid:
                tasks.append({"kind": "pull", "df_tag": tag, "df_path": path, "init_alpha": float(a), "cost_gate": tw_gate_p, "min_age_hr": 1e9, "pull_prio": "gpu", "factor": float(a), "pred_arr": pred, **kw, "meta": {**mbase, "policy": "tweedie_no_pull"}})
                tasks.append({"kind": "pull", "df_tag": tag, "df_path": path, "init_alpha": float(a), "cost_gate": 0.0, "min_age_hr": 0.25, "pull_prio": "pred_rem_cost", "factor": float(a), "pred_arr": tru, **kw, "meta": {**mbase, "policy": "oracle_pull_15m"}})

    print(f"[Module J Fair Ablation] Running {len(tasks)} sims across {MAX_WORKERS} workers...", flush=True)
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        rows = list(ex.map(_worker, tasks))

    ab_df = pd.DataFrame(rows)
    base_j = pd.read_csv(RESULTS_DIR / "j_pull_migration_full.csv")
    # Combine with no_wait and pull_tweedie_15m from j_pull_migration_full.csv
    full_df = pd.concat([base_j[base_j["policy"].isin(["no_wait", "pull_tweedie_15m", "pull_note_15m"])], ab_df], ignore_index=True)

    # Normalize against exact no_wait of each (trace, split, regime)
    nw_map = {}
    for (tr, sp, rg), g in full_df[full_df["policy"] == "no_wait"].groupby(["trace", "split", "regime"]):
        nw_map[(tr, sp, rg)] = (float(g["total_cloud_cost"].iloc[0]), float(g["avg_jct_hr"].iloc[0]), float(g["p90_jct_hr"].iloc[0]))

    full_df["cost_savings_pct"] = [100.0 * (1.0 - c / nw_map[(tr, sp, rg)][0]) for tr, sp, rg, c in zip(full_df["trace"], full_df["split"], full_df["regime"], full_df["total_cloud_cost"])]
    full_df["jct_increase_pct"] = [100.0 * (j / nw_map[(tr, sp, rg)][1] - 1.0) for tr, sp, rg, j in zip(full_df["trace"], full_df["split"], full_df["regime"], full_df["avg_jct_hr"])]
    full_df["p90_increase_pct"] = [100.0 * (p / nw_map[(tr, sp, rg)][2] - 1.0) for tr, sp, rg, p in zip(full_df["trace"], full_df["split"], full_df["regime"], full_df["p90_jct_hr"])]
    full_df.to_csv(RESULTS_DIR / "j_ablation_fair_full.csv", index=False)

    summary_rows: List[Dict[str, Any]] = []
    for (tr, rg, pol), g_test in full_df[(full_df["split"] == "test") & (full_df["policy"] != "no_wait")].groupby(["trace", "regime", "policy"]):
        val_rg = "vm_boot2m_ovh2m1m" if rg == "corr34_boot2m_ovh2m1m" else rg
        g_val = full_df[(full_df["trace"] == tr) & (full_df["split"] == "val") & (full_df["regime"] == val_rg) & (full_df["policy"] == pol)]
        e2 = evaluate_envelope_under_cap(g_test, 2.0)
        e5 = evaluate_envelope_under_cap(g_test, 5.0)
        vf2 = evaluate_val_frozen_policy(g_val, g_test, 2.0, "factor") if not g_val.empty else {}
        vf5 = evaluate_val_frozen_policy(g_val, g_test, 5.0, "factor") if not g_val.empty else {}
        # Find p90 at best grid point under +2% and +5% JCT
        u2 = g_test[g_test["jct_increase_pct"] <= 2.0]
        u5 = g_test[g_test["jct_increase_pct"] <= 5.0]
        p90_2 = float(u2.loc[u2["cost_savings_pct"].idxmax(), "p90_jct_hr"]) if not u2.empty else np.nan
        p90_5 = float(u5.loc[u5["cost_savings_pct"].idxmax(), "p90_jct_hr"]) if not u5.empty else np.nan
        summary_rows.append({
            "trace": tr, "regime": rg, "policy": pol,
            "pareto_2pct": e2["pareto_interp_pct"], "pareto_5pct": e5["pareto_interp_pct"],
            "vf2_sav": vf2.get("test_savings_pct", np.nan), "vf2_jct": vf2.get("test_jct_increase_pct", np.nan),
            "vf5_sav": vf5.get("test_savings_pct", np.nan), "vf5_jct": vf5.get("test_jct_increase_pct", np.nan),
            "p90_at_2pct_hr": p90_2, "p90_at_5pct_hr": p90_5,
        })
    sum_df = pd.DataFrame(summary_rows)
    sum_df.to_csv(RESULTS_DIR / "j_ablation_fair_summary.csv", index=False)
    print(sum_df.to_string(index=False))
    print(f"\n[Module J Fair Ablation DONE] Elapsed {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
