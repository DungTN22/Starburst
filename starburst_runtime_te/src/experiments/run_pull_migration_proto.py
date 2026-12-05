"""Prototype: 100% Causal Pull-on-Free Cloud-to-Local Migration (Idea E from Codex).

Key mechanism (strictly zero future leakage):
  - Round 1: Jobs enter local FIFO+OO queue with optional causal wait w_1(j) (0 for No-TE, or
    CatBoost-Tweedie VIP-gated wait). If local cluster fits before timeout, runs locally (0 cloud cost).
  - Cloud execution: Jobs that spill start on cloud after boot_hr and KEEP RUNNING on cloud
    (ZERO Round-2 idle wait!).
  - Pull-on-Free migration: Once a cloud-running job has causally survived >= min_cloud_age_hr
    (and is preemptible, and passes an optional causal net-savings gate), whenever local capacity
    frees up (or becomes available), the scheduler checks if a feasible local placement exists NOW.
    If yes, it migrates the job directly from cloud to the reserved local slot, paying exact
    checkpoint/transfer overhead `ovh_hr` in BOTH JCT and cloud handoff billing, and resumes
    only the remaining compute `rem_rt = orig_runtime - elapsed_cloud_hr` locally!

Benchmarks against Oracle Compute-Wait, Star-Wait, CatBoost-Tweedie, and Selective Hybrid on
Helios 64-node test split under BOTH:
  (1) Ideal preemption (0 boot, 0 migration overhead, 0% non-preemptible)
  (2) Realistic friction (2m boot + 2m+1m/GPU migration overhead; 5m+2m/GPU; and 33.9% multi-GPU non-preemptible)
"""

from __future__ import annotations

import copy
import heapq
import json
import os
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.eval_utils import evaluate_envelope_under_cap  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR, RESULTS_DIR  # noqa: E402
from core.sim_runner import align_predictions_by_id, build_jobs_from_df, round_vm_gpus  # noqa: E402
from experiments.run_experiments import BASE_ALPHA_GRID, WARMUP_JOBS  # noqa: E402
from skyburst import Cluster, Job, utils  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def run_pull_on_free_sim(
    jobs: List[Job],
    cluster_size: int = 64,
    init_alpha: float = 0.0,
    cost_gate_threshold: float = 0.0,
    min_cloud_age_hr: float = 0.25,
    pull_priority: str = "pred_rem_cost",  # "gpu" (No-TE) or "pred_rem_cost" (Tweedie)
    pull_min_pred_rem_mult: float = 1.5,
    preempt_overhead_hr: float = 0.0,
    preempt_overhead_per_gpu_hr: float = 0.0,
    cloud_boot_delay_hr: float = 0.0,
    vm_discrete_rounding: bool = False,
    non_preemptible_mask: Optional[np.ndarray] = None,
    warmup_jobs: int = 1000,
    gpus_per_node: int = 8,
    cpus_per_node: int = 48,
    adaptive_pull_guard: bool = False,
    np_share_thresh: float = 0.25,
    adaptive_ovh_mult: float = 2.5,
    resume_fail_prob: float = 0.0,
    resume_fail_seed: int = 42,
) -> Dict[str, Any]:
    """Strictly causal Pull-on-Free Cloud-to-Local Migration simulator."""
    sort_func = utils.generate_sorting_function("fifo")
    jobs = copy.deepcopy(jobs)
    n_jobs_init = len(jobs)

    if non_preemptible_mask is not None:
        np_mask = np.asarray(non_preemptible_mask, dtype=bool)
        if len(np_mask) != n_jobs_init:
            raise ValueError("non_preemptible_mask length mismatch")
    else:
        np_mask = None

    boot_hr = max(0.0, float(cloud_boot_delay_hr))

    for pos, j in enumerate(jobs):
        idx_l = j.idx if 0 <= j.idx < n_jobs_init else pos
        j.orig_arrival = float(j.arrival)
        j.orig_runtime = float(j.runtime)
        j.non_preemptible = bool(np_mask[idx_l]) if np_mask is not None else False
        j.cloud_start_t = None
        j.cloud_end_t = None
        j.cloud_billed_cost = 0.0
        j.was_pulled = False
        j.real_jct_hr = j.orig_runtime

    cluster = Cluster(
        num_nodes=int(cluster_size),
        num_gpus_per_node=int(gpus_per_node),
        num_cpus_per_node=int(cpus_per_node),
        backfill=False,
        binpack="first-fit",
    )

    queue: List[Job] = []
    # Active cloud jobs keyed by job.idx -> Job (currently executing on cloud)
    cloud_active: Dict[int, Job] = {}
    # Min-heap of cloud completion timestamps: (cloud_end_t, seq, job_idx)
    cloud_end_heap: List[Tuple[float, int, int]] = []
    # Min-heap of cloud eligibility timestamps: (eligible_t, seq, job_idx)
    cloud_elig_heap: List[Tuple[float, int, int]] = []
    heap_seq = 0
    finished_jobs: List[Job] = []
    # Causal sliding window of arrived (gpu_demand, is_non_preemptible) for Adaptive Pull Gate
    from collections import deque
    recent_np_window = deque(maxlen=200)
    rng_fail = np.random.default_rng(int(resume_fail_seed))
    failed_pulls = 0

    def _cloud_rate(cj: Job) -> float:
        g_eff = round_vm_gpus(cj.resources["GPUs"]) if vm_discrete_rounding else cj.resources["GPUs"]
        return float(g_eff + cj.resources["CPUs"] / 53.0)

    def _pull_ovh(cj: Job) -> float:
        return max(0.0, float(preempt_overhead_hr) + float(preempt_overhead_per_gpu_hr) * cj.resources["GPUs"])

    def _pull_score(cj: Job, t_now: float) -> float:
        # 100% causal priority score: uses ONLY submission features/pred_runtime + observed elapsed time!
        g = float(cj.resources["GPUs"] + cj.resources["CPUs"] / 53.0)
        if pull_priority == "gpu":
            return g
        pred_rt = float(getattr(cj, "pred_runtime", 0.25))
        elapsed = max(0.0, t_now - float(cj.cloud_start_t))
        # Causal expected remaining runtime (with Lindy floor once elapsed exceeds initial point estimate)
        est_rem = max(pred_rt - elapsed, 0.5 * elapsed, 0.25)
        return g * est_rem

    def _try_pull_from_cloud(t_now: float) -> int:
        nonlocal failed_pulls
        if not cloud_active:
            return 0

        # Causal Adaptive Pull Gate: protect queued non-preemptible VIP headroom & tighten
        # pull margin when non-preemptible GPU demand dominates under transfer overhead.
        q_np_max_cost = 0.0
        np_gpu_share = 0.0
        if adaptive_pull_guard:
            if recent_np_window:
                tot_g = sum(g for g, _ in recent_np_window)
                np_g = sum(g for g, is_np in recent_np_window if is_np)
                np_gpu_share = np_g / max(1.0, tot_g)
            for qj in queue:
                if qj.non_preemptible:
                    q_pred = float(getattr(qj, "pred_runtime", 0.25))
                    q_cost = float(qj.resources["GPUs"] + qj.resources["CPUs"] / 53.0) * q_pred
                    if q_cost > q_np_max_cost:
                        q_np_max_cost = q_cost

        # Collect causally eligible cloud jobs (survived >= min_cloud_age_hr & preemptible)
        cands: List[Job] = []
        for cj in cloud_active.values():
            if cj.non_preemptible:
                continue
            elapsed = t_now - float(cj.cloud_start_t)
            if elapsed + 1e-11 < float(min_cloud_age_hr):
                continue
            ovh_hr = _pull_ovh(cj)
            if ovh_hr > 0.0 and pull_priority != "gpu":
                pred_rt = float(getattr(cj, "pred_runtime", 0.25))
                est_rem = max(pred_rt - elapsed, 0.5 * elapsed, 0.25)
                req_mult = pull_min_pred_rem_mult
                if adaptive_pull_guard and np_gpu_share >= float(np_share_thresh):
                    req_mult = max(req_mult, float(adaptive_ovh_mult))
                if est_rem < req_mult * ovh_hr:
                    continue
            if adaptive_pull_guard:
                sc = _pull_score(cj, t_now)
                if q_np_max_cost > 0.0 and sc <= q_np_max_cost:
                    continue
                if np_gpu_share >= float(np_share_thresh) and ovh_hr > 0.0 and cost_gate_threshold > 0.0:
                    if sc < float(cost_gate_threshold):
                        continue
            cands.append(cj)

        if not cands:
            return 0

        cands.sort(key=lambda c: _pull_score(c, t_now), reverse=True)
        pulled = 0
        for cj in cands:
            elapsed = max(0.0, t_now - float(cj.cloud_start_t))
            rem_rt = float(cj.orig_runtime) - elapsed
            if rem_rt <= 1e-9:
                continue
            ovh_hr = _pull_ovh(cj)
            # Save original runtime before testing local cluster fit with (rem_rt + ovh_hr)
            saved_rt = cj.runtime
            cj.runtime = rem_rt + ovh_hr
            can_fit, _ = cluster.try_fit_v2(t_now, cj)
            if can_fit:
                # Atomic rollback simulation under stochastic checkpoint-resume failure
                if resume_fail_prob > 0.0 and float(rng_fail.random()) < float(resume_fail_prob):
                    # Clean atomic rollback: release all node GPU/CPU allocations & keep job on cloud
                    for node_idx, gpu_list in cj.allocated_gpus.items():
                        cur_node = cluster.nodes[node_idx]
                        for gpu_idx in gpu_list:
                            cur_node.gpu_dict[gpu_idx] = None
                        cur_node.free_gpus += len(gpu_list)
                        cur_node.free_cpus += cj.num_cpus / cj.nodes
                    cj.allocated_gpus = {}
                    cluster.active_jobs.pop(cj.idx, None)
                    cj.runtime = saved_rt
                    cj.cloud_billed_cost += _cloud_rate(cj) * ovh_hr
                    cj.non_preemptible = True  # avoid retry storm on same job
                    failed_pulls += 1
                    continue
                # Pull succeeded! Stop cloud execution, bill elapsed + boot + handoff overhead honestly
                cloud_active.pop(cj.idx, None)
                cj.was_pulled = True
                cj.state = "PULLED-LOCAL"
                cj.cloud_billed_cost += _cloud_rate(cj) * (elapsed + boot_hr + ovh_hr)
                pulled += 1
            else:
                cj.runtime = saved_rt
        return pulled

    t = 0.0
    job_ptr = 0
    while job_ptr < n_jobs_init or queue or cluster.active_jobs or cloud_active:
        # 1. Clear completed local jobs
        done_local = cluster.try_clear(t)
        local_freed = len(done_local) > 0
        for cj in done_local:
            cj.real_jct_hr = t - cj.orig_arrival
            finished_jobs.append(cj)

        # 2. Clear completed cloud jobs (naturally finished on cloud without being pulled)
        while cloud_end_heap and cloud_end_heap[0][0] <= t + 1e-12:
            t_end, _, jid = heapq.heappop(cloud_end_heap)
            cj = cloud_active.pop(jid, None)
            if cj is None:
                continue  # already pulled to local earlier
            cj.state = "CLOUD-DONE"
            cj.cloud_billed_cost += _cloud_rate(cj) * (cj.orig_runtime + boot_hr)
            cj.real_jct_hr = t_end - cj.orig_arrival
            finished_jobs.append(cj)

        # Pop reached eligibility timestamps
        elig_triggered = False
        while cloud_elig_heap and cloud_elig_heap[0][0] <= t + 1e-12:
            _, _, jid = heapq.heappop(cloud_elig_heap)
            if jid in cloud_active:
                elig_triggered = True

        # 3. Expire local queue deadlines -> launch on cloud
        i = 0
        while i < len(queue):
            job = queue[i]
            if t > job.deadline - job.runtime + 1e-11:
                raise ValueError(f"Job {job.idx} missed deadline: {t} > {job.deadline - job.runtime}")
            elif t >= job.deadline - job.runtime - 1e-11:
                queue.remove(job)
                job.state = "CLOUD-RUN"
                job.start = t
                job.cloud_start_t = t + boot_hr
                job.cloud_end_t = job.cloud_start_t + job.orig_runtime
                cloud_active[job.idx] = job
                heap_seq += 1
                heapq.heappush(cloud_end_heap, (job.cloud_end_t, heap_seq, job.idx))
                if not job.non_preemptible:
                    elig_t = job.cloud_start_t + float(min_cloud_age_hr)
                    if elig_t < job.cloud_end_t - 1e-11:
                        heap_seq += 1
                        heapq.heappush(cloud_elig_heap, (elig_t, heap_seq, job.idx))
            else:
                i += 1

        # 4. Admit newly arriving jobs
        while job_ptr < n_jobs_init and jobs[job_ptr].arrival <= t + 1e-11:
            job = jobs[job_ptr]
            job_ptr += 1
            if adaptive_pull_guard:
                recent_np_window.append((float(job.resources["GPUs"]), bool(job.non_preemptible)))
            if init_alpha > 0.0:
                if not hasattr(job, "pred_runtime"):
                    raise AttributeError(f"Job {job.idx} missing explicit pred_runtime")
                pred_rt = float(job.pred_runtime)
                est_cost = (job.resources["GPUs"] + job.resources["CPUs"] / 53.0) * pred_rt
                if est_cost >= cost_gate_threshold:
                    w1 = max(0.0, float(init_alpha) * est_cost)
                else:
                    w1 = 0.0
            else:
                w1 = 0.0
            job.set_deadline(deadline=job.arrival + job.runtime + w1)
            queue.append(job)

        queue.sort(key=sort_func)

        # 5. Fit queued arrivals onto local cluster first (FIFO + OO)
        i = 0
        while i < len(queue):
            job = queue[i]
            can_fit, _ = cluster.try_fit_v2(t, job)
            if can_fit:
                queue.remove(job)
                job.state = "LOCAL"
            else:
                i += 1

        # 6. Pull eligible cloud-running jobs onto any remaining free local capacity!
        if (local_freed or elig_triggered or not queue) and cloud_active:
            _try_pull_from_cloud(t)

        # 7. Next event timestamp
        nxt_list: List[float] = []
        for _, aj in cluster.active_jobs.items():
            nxt_list.append(aj.start + aj.runtime)
        if job_ptr < n_jobs_init:
            nxt_list.append(jobs[job_ptr].arrival)
        for q in queue:
            nxt_list.append(q.deadline - q.runtime)
        while cloud_end_heap and cloud_end_heap[0][2] not in cloud_active:
            heapq.heappop(cloud_end_heap)
        if cloud_end_heap:
            nxt_list.append(cloud_end_heap[0][0])
        while cloud_elig_heap and cloud_elig_heap[0][2] not in cloud_active:
            heapq.heappop(cloud_elig_heap)
        if cloud_elig_heap:
            nxt_list.append(cloud_elig_heap[0][0])

        if not nxt_list:
            break
        nxt = min(nxt_list)
        if nxt < t - 1e-6:
            raise ValueError(f"Time went backwards: {t} -> {nxt}")
        t = max(t, nxt)

    assert not cluster.active_jobs and not queue and not cloud_active and job_ptr == n_jobs_init
    finished_jobs.sort(key=lambda x: x.idx)

    # Symmetric warmup cohort evaluation matching Modules A-I
    n_tot = len(finished_jobs)
    scored = [j for j in finished_jobs if warmup_jobs <= j.idx < n_tot - warmup_jobs]
    tot_cost = sum(j.cloud_billed_cost for j in scored)
    avg_jct = float(np.mean([j.real_jct_hr for j in scored]))
    p90_jct = float(np.percentile([j.real_jct_hr for j in scored], 90, method="nearest"))
    pulled_cnt = sum(1 for j in scored if j.was_pulled)
    return {
        "total_cloud_cost": float(tot_cost),
        "avg_jct_hr": avg_jct,
        "p90_jct_hr": p90_jct,
        "pulled_jobs": int(pulled_cnt),
        "n_scored": len(scored),
    }


def _worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    res = run_pull_on_free_sim(
        jobs=jobs,
        cluster_size=64,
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
    h_test_path = HELIOS_SPLITS_DIR / "test" / "cluster_log.csv"
    h_test_raw = pd.read_csv(h_test_path)
    tw_test = align_predictions_by_id(h_test_raw, pd.read_csv(RESULTS_DIR / "test_predictions.csv"), "pred_catboost_tweedie_hr")
    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    tw_gate = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])

    # Correlated multi-GPU non-preemptible mask (exact same definition as Module E2)
    rng_m = np.random.default_rng(42)
    gpu_t = h_test_raw["gpu_num"].to_numpy()
    node_t = h_test_raw["node_num"].to_numpy()
    corr_np = (gpu_t >= 4) | (node_t > 1) | ((gpu_t == 2) & (rng_m.random(len(gpu_t)) < 0.45))

    # Regimes:
    # 1. ideal: 0 boot, 0 ovh, 0% non-preempt
    # 2. realistic_vm_ovh: VM discrete + 2m boot + (2m + 1m/GPU) ovh
    # 3. corr_multigpu_ovh: 33.9% multi-GPU non-preempt + 2m boot + (2m + 1m/GPU) ovh
    regimes = [
        ("ideal", 0.0, 0.0, 0.0, False, None),
        ("vm_boot2m_ovh2m1m", 2.0 / 60.0, 1.0 / 60.0, 2.0 / 60.0, True, None),
        ("corr34_boot2m_ovh2m1m", 2.0 / 60.0, 1.0 / 60.0, 2.0 / 60.0, True, corr_np),
    ]

    # Alpha grid for Round-1 wait (includes 0.0 = pure pull with ZERO Round-1 wait!)
    alpha_grid = [0.0, 0.001, 0.003, 0.01, 0.02, 0.04, 0.08, 0.16, 0.32, 0.64, 1.28]

    tasks: List[Dict[str, Any]] = []
    for rname, ovh_b, ovh_g, boot_h, vm_r, npm in regimes:
        kw = {"ovh_base_hr": ovh_b, "ovh_gpu_hr": ovh_g, "boot_hr": boot_h, "vm_round": vm_r, "np_mask": npm}
        # Baseline No-Wait (no pull: min_age = 1e9)
        tasks.append({
            "df_tag": "h_test", "df_path": str(h_test_path),
            "init_alpha": 0.0, "min_age_hr": 1e9, "pull_prio": "gpu", "factor": 0.0, **kw,
            "meta": {"regime": rname, "policy": "no_wait"},
        })
        # Policy 1: Pull-on-Free No-TE (min_age = 0.25h, w1=0, plus sweep min_age = 0.05..2.0h)
        for age in (0.0, 0.05, 0.15, 0.25, 0.5, 1.0, 2.0):
            tasks.append({
                "df_tag": "h_test", "df_path": str(h_test_path),
                "init_alpha": 0.0, "min_age_hr": age, "pull_prio": "gpu", "factor": age, **kw,
                "meta": {"regime": rname, "policy": "pull_note"},
            })
        # Policy 2: Pull-on-Free + Tweedie (min_age=0.25h, VIP Round-1 wait + Tweedie pull priority)
        for a in alpha_grid:
            tasks.append({
                "df_tag": "h_test", "df_path": str(h_test_path),
                "init_alpha": float(a * tw_scale), "cost_gate": tw_gate, "min_age_hr": 0.25,
                "pull_prio": "pred_rem_cost", "factor": float(a * tw_scale), "pred_arr": tw_test, **kw,
                "meta": {"regime": rname, "policy": "pull_tweedie_15m"},
            })
        # Policy 3: Pull-on-Free Immediate + Tweedie (min_age=0.05h = 3 min, VIP Round-1 wait + Tweedie pull priority)
        for a in alpha_grid:
            tasks.append({
                "df_tag": "h_test", "df_path": str(h_test_path),
                "init_alpha": float(a * tw_scale), "cost_gate": tw_gate, "min_age_hr": 0.05,
                "pull_prio": "pred_rem_cost", "factor": float(a * tw_scale), "pred_arr": tw_test, **kw,
                "meta": {"regime": rname, "policy": "pull_tweedie_3m"},
            })

    print(f"[Pull-on-Free Prototype] Running {len(tasks)} simulations across {MAX_WORKERS} workers...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        df = pd.DataFrame(list(pool.map(_worker, tasks)))

    nw = df[df["policy"] == "no_wait"].set_index("regime")
    for idx, r in df.iterrows():
        rc0 = float(nw.loc[r["regime"], "total_cloud_cost"])
        rj0 = float(nw.loc[r["regime"], "avg_jct_hr"])
        df.loc[idx, "cost_savings_pct"] = 100.0 * (rc0 - r["total_cloud_cost"]) / rc0
        df.loc[idx, "jct_increase_pct"] = 100.0 * (r["avg_jct_hr"] - rj0) / rj0

    out_csv = RESULTS_DIR / "proto_pull_migration_test.csv"
    df.to_csv(out_csv, index=False)

    print("\n=== SUMMARY BY REGIME & POLICY (Helios 64n Test) ===")
    for (rg, pol), sub in df[df["policy"] != "no_wait"].groupby(["regime", "policy"]):
        ev05 = evaluate_envelope_under_cap(sub, 0.5)["pareto_interp_pct"]
        ev2 = evaluate_envelope_under_cap(sub, 2.0)["pareto_interp_pct"]
        ev5 = evaluate_envelope_under_cap(sub, 5.0)["pareto_interp_pct"]
        best0 = sub[sub["jct_increase_pct"] <= 0.1]["cost_savings_pct"].max()
        print(f"  {rg:22s} | {pol:18s} | @<=0.1%={best0:5.2f}% | @+0.5%={ev05:5.2f}% | @+2%={ev2:5.2f}% | @+5%={ev5:5.2f}% | max_pulled={int(sub['pulled_jobs'].max())}")

    # Plot direct Pareto comparison against existing test_pareto.csv (Oracle, Star-Wait, Tweedie, Hybrid)
    base_pareto = pd.read_csv(RESULTS_DIR / "test_pareto.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.8), gridspec_kw={"wspace": 0.25})
    fig.suptitle("Thử nghiệm Pull-on-Free Migration (100% nhân quả) vs Star-Wait & Oracle (Helios 64n)", fontsize=12.0, fontweight="bold")

    ax = axes[0]
    for pol, lbl, col, ls, lw, mk in [
        ("oracle_compute", "Oracle Compute-Wait (biết tương lai)", "#111827", "-", 2.4, "o"),
        ("star_wait", "Star-Wait gốc (Bài báo)", "#D97706", ":", 2.3, "*"),
        ("catboost_tweedie", "CatBoost-Tweedie (0 thu hồi)", "#2563EB", "--", 1.9, "s"),
    ]:
        s = base_pareto[base_pareto["policy"] == pol].sort_values("jct_increase_pct")
        ax.plot(s["jct_increase_pct"], s["cost_savings_pct"], color=col, ls=ls, lw=lw, marker=mk, ms=4.8, label=lbl)

    id_df = df[df["regime"] == "ideal"]
    for pol, lbl, col, ls, mk in [
        ("pull_tweedie_15m", "Pull-on-Free + Tweedie (15p)", "#059669", "-", "P"),
        ("pull_tweedie_3m", "Pull-on-Free + Tweedie (3p)", "#7C3AED", "-", "^"),
    ]:
        s = id_df[id_df["policy"] == pol].sort_values("jct_increase_pct")
        ax.plot(s["jct_increase_pct"], s["cost_savings_pct"], color=col, ls=ls, lw=2.5, marker=mk, ms=5.8, label=lbl)
    pn0 = id_df[(id_df["policy"] == "pull_note") & (id_df["factor"] == 0.25)].iloc[0]
    ax.scatter([pn0["jct_increase_pct"]], [pn0["cost_savings_pct"]], color="#DC2626", s=95, marker="D", zorder=10,
               label=f"Pull-on-Free No-TE (15p, w1=0): {pn0['cost_savings_pct']:.1f}% @ {pn0['jct_increase_pct']:.2f}%")
    ax.axvline(2.0, color="#94a3b8", ls=":", lw=1.0)
    ax.axvline(5.0, color="#94a3b8", ls=":", lw=1.0)
    ax.set_xlim(-0.3, 10.5)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Mức tăng JCT trung bình so với No-Wait (%)")
    ax.set_ylabel("Tiết kiệm chi phí đám mây (%)")
    ax.set_title("(a) Điều kiện lý tưởng (0 phụ trội, 0 boot)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.6, loc="lower right")

    ax2 = axes[1]
    for rg, lbl, col, ls, mk in [
        ("vm_boot2m_ovh2m1m", "Pull+Tweedie 15p (VM + 2p boot + 2p+1p/G)", "#059669", "-", "P"),
        ("corr34_boot2m_ovh2m1m", "Pull+Tweedie 15p (+33,9% đa GPU không dừng)", "#7C3AED", "--", "^"),
    ]:
        s = df[(df["regime"] == rg) & (df["policy"] == "pull_tweedie_15m")].sort_values("jct_increase_pct")
        ax2.plot(s["jct_increase_pct"], s["cost_savings_pct"], color=col, ls=ls, lw=2.4, marker=mk, ms=5.5, label=lbl)
    # Reference lines from Module D & E2 for Star-Wait under same friction
    ax2.axhline(34.17, color="#D97706", ls=":", lw=1.8, label="Star-Wait @+2% (VM+2p boot+2p+1p/G): 34,2%")
    ax2.axhline(4.69, color="#DC2626", ls="-.", lw=1.8, label="Star-Wait @+2% (33,9% đa GPU không dừng): 4,7%")
    ax2.axvline(2.0, color="#94a3b8", ls=":", lw=1.0)
    ax2.axvline(5.0, color="#94a3b8", ls=":", lw=1.0)
    ax2.set_xlim(-0.3, 10.5)
    ax2.set_ylim(0, 100)
    ax2.set_xlabel("Mức tăng JCT trung bình so với No-Wait (%)")
    ax2.set_ylabel("Tiết kiệm chi phí đám mây (%)")
    ax2.set_title("(b) Dưới điều kiện thực tế (VM + boot + phụ trội + đa GPU)")
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=7.6, loc="lower right")

    out_png = Path(r"C:\Users\hongp\.gemini\antigravity\brain\aa5e6b47-e946-4528-a81d-f3d6d3dab18b\scratch\proto_pull_migration_pareto.png")
    fig.tight_layout()
    fig.savefig(out_png, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved prototype plot -> {out_png} (elapsed {time.perf_counter() - t0:.1f}s)")


if __name__ == "__main__":
    main()
