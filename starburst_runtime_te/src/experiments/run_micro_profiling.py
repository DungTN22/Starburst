"""Module A: Causal VIP Cost-Gated 1-Epoch Micro-Profiling on Helios 64n & Philly 36n."""

from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.eval_utils import evaluate_envelope_under_cap, evaluate_val_frozen_policy  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR, PROJECT_ROOT as ROOT, RESULTS_DIR  # noqa: E402
from core.sim_runner import align_predictions_by_id, build_jobs_from_df, run_hybrid_star_sim  # noqa: E402
from experiments.run_experiments import BASE_ALPHA_GRID, WARMUP_JOBS  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
QUANTILE_GATES = [5, 10, 20, 100]
PROF_OVH_MIN = [0.0, 1.0, 2.0, 5.0]  # 0.0 = zero-overhead noisy-oracle sensitivity; >0 = causal delayed release probe

_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def _sim_worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task["pred_arr"])
    alpha = float(task["factor"])
    res = run_hybrid_star_sim(
        jobs=jobs,
        cluster_size=int(task["cluster_size"]),
        beta=0.0,
        init_alpha=alpha,
        preempt_cloud_ratio=-1.0,
        long_job_thres=-1.0,
        cost_gate_threshold=0.0,
        profile_mask=task.get("profile_mask"),
        profile_overhead_hr=float(task["prof_ovh_min"]) / 60.0,
        symmetric_warmup_cohort=True,
        warmup_jobs=WARMUP_JOBS,
        gpus_per_node=8,
        cpus_per_node=48,
    )
    st = res["summary_stats"]
    out = dict(task["meta"])
    out.update(
        {
            "factor": alpha,
            "total_cloud_cost": float(st["total_cloud_cost"]),
            "profiling_cost": float(st["profiling_cost"]),
            "total_billed_with_prof_cost": float(st["total_billed_with_prof_cost"]),
            "avg_jct_hr": float(st["avg_jct"]),
            "profiled_jobs": int(st["profiled_jobs"]),
            "profiling_gpu_hours": float(st["profiling_gpu_hours"]),
            "scored_jobs": int(st["scored_jobs"]),
        }
    )
    return out


def main() -> None:
    t_start = time.perf_counter()
    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale_h = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])

    h_val_raw = pd.read_csv(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_raw = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    h_val_pred = pd.read_csv(RESULTS_DIR / "val_predictions.csv")
    h_test_pred = pd.read_csv(RESULTS_DIR / "test_predictions.csv")

    p_val_raw = pd.read_csv(RESULTS_DIR / "philly_val_raw.csv")
    p_test_raw = pd.read_csv(RESULTS_DIR / "philly_test_raw.csv")
    p_val_pred = pd.read_csv(RESULTS_DIR / "philly_val_predictions.csv")
    p_test_pred = pd.read_csv(RESULTS_DIR / "philly_test_predictions.csv")

    h_val_tw = align_predictions_by_id(h_val_raw, h_val_pred, "pred_catboost_tweedie_hr")
    h_test_tw = align_predictions_by_id(h_test_raw, h_test_pred, "pred_catboost_tweedie_hr")
    p_val_tw = align_predictions_by_id(p_val_raw, p_val_pred, "pred_catboost_tweedie_hr")
    p_test_tw = align_predictions_by_id(p_test_raw, p_test_pred, "pred_catboost_tweedie_hr")

    # Strict val cutoff (only val jobs completed < cut_test for threshold calculation)
    h_cut_test = pd.to_datetime(h_test_raw["submit_time"]).min()
    h_strict_val_mask = (pd.to_datetime(h_val_raw["end_time"]) < h_cut_test).to_numpy()
    p_cut_test = pd.to_datetime(p_test_raw["submit_time"]).min()
    p_strict_val_mask = (pd.to_datetime(p_val_raw["end_time"]) < p_cut_test).to_numpy()

    traces = {
        "helios": {
            "val_tag": "h_val",
            "val_path": str(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv"),
            "df_tag": "h_test",
            "df_path": str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv"),
            "csize": 64,
            "val_cost_strict": ((h_val_raw["gpu_num"].to_numpy(dtype=float) + h_val_raw["cpu_num"].to_numpy(dtype=float) / 53.0) * h_val_tw)[h_strict_val_mask],
            "val_cost_all": (h_val_raw["gpu_num"].to_numpy(dtype=float) + h_val_raw["cpu_num"].to_numpy(dtype=float) / 53.0) * h_val_tw,
            "val_tw": h_val_tw,
            "val_true_hr": h_val_raw["duration"].to_numpy(dtype=float) / 3600.0,
            "test_est_cost": (h_test_raw["gpu_num"].to_numpy(dtype=float) + h_test_raw["cpu_num"].to_numpy(dtype=float) / 53.0) * h_test_tw,
            "test_tw": h_test_tw,
            "test_true_hr": h_test_raw["duration"].to_numpy(dtype=float) / 3600.0,
            "scale": tw_scale_h,
        },
        "philly": {
            "val_tag": "p_val",
            "val_path": str(RESULTS_DIR / "philly_val_raw.csv"),
            "df_tag": "p_test",
            "df_path": str(RESULTS_DIR / "philly_test_raw.csv"),
            "csize": 36,
            "val_cost_strict": (p_val_raw["gpu_num"].to_numpy(dtype=float) * p_val_tw)[p_strict_val_mask],
            "val_cost_all": p_val_raw["gpu_num"].to_numpy(dtype=float) * p_val_tw,
            "val_tw": p_val_tw,
            "val_true_hr": p_val_raw["runtime_hr"].to_numpy(dtype=float),
            "test_est_cost": p_test_raw["gpu_num"].to_numpy(dtype=float) * p_test_tw,
            "test_tw": p_test_tw,
            "test_true_hr": p_test_raw["runtime_hr"].to_numpy(dtype=float),
            "scale": 1.0,
        },
    }

    tasks: List[Dict[str, Any]] = []
    for tname, cfg in traces.items():
        # Validation baseline (for zero-hindsight val-frozen alpha selection) & test baseline (q=0%)
        tasks.append({"df_tag": cfg["val_tag"], "df_path": cfg["val_path"], "cluster_size": cfg["csize"], "factor": 0.0, "pred_arr": cfg["val_tw"], "profile_mask": None, "prof_ovh_min": 0.0, "meta": {"trace": tname, "split": "val", "gate_q_pct": 0, "err_std": 0.0, "seed": 0, "prof_ovh_min": 0.0, "label": "no_wait"}})
        tasks.append({"df_tag": cfg["df_tag"], "df_path": cfg["df_path"], "cluster_size": cfg["csize"], "factor": 0.0, "pred_arr": cfg["test_tw"], "profile_mask": None, "prof_ovh_min": 0.0, "meta": {"trace": tname, "split": "test", "gate_q_pct": 0, "err_std": 0.0, "seed": 0, "prof_ovh_min": 0.0, "label": "no_wait"}})
        for a in BASE_ALPHA_GRID:
            tasks.append({"df_tag": cfg["val_tag"], "df_path": cfg["val_path"], "cluster_size": cfg["csize"], "factor": float(a * cfg["scale"]), "pred_arr": cfg["val_tw"], "profile_mask": None, "prof_ovh_min": 0.0, "meta": {"trace": tname, "split": "val", "gate_q_pct": 0, "err_std": 0.0, "seed": 42, "prof_ovh_min": 0.0, "label": "tweedie_q0"}})
            tasks.append({"df_tag": cfg["df_tag"], "df_path": cfg["df_path"], "cluster_size": cfg["csize"], "factor": float(a * cfg["scale"]), "pred_arr": cfg["test_tw"], "profile_mask": None, "prof_ovh_min": 0.0, "meta": {"trace": tname, "split": "test", "gate_q_pct": 0, "err_std": 0.0, "seed": 42, "prof_ovh_min": 0.0, "label": "tweedie_q0"}})

        for q in QUANTILE_GATES:
            tau = -1.0 if q == 100 else float(np.percentile(cfg["val_cost_strict"], 100 - q))
            pmask_test = np.ones(len(cfg["test_true_hr"]), dtype=bool) if q == 100 else (cfg["test_est_cost"] >= tau)
            pmask_val = np.ones(len(cfg["val_true_hr"]), dtype=bool) if q == 100 else (cfg["val_cost_all"] >= tau)

            # Also run val sweep for q at ovh=1m (used to freeze out-of-sample factor per gate/cap)
            rng_v = np.random.default_rng(142 + q + (0 if tname == "helios" else 1000))
            prof_rt_val = np.where(pmask_val, np.maximum(1.0 / 3600.0, cfg["val_true_hr"] + rng_v.normal(0.0, 0.13 * cfg["val_true_hr"])), cfg["val_tw"])
            for a in BASE_ALPHA_GRID:
                tasks.append({"df_tag": cfg["val_tag"], "df_path": cfg["val_path"], "cluster_size": cfg["csize"], "factor": float(a * cfg["scale"]), "pred_arr": prof_rt_val, "profile_mask": pmask_val, "prof_ovh_min": 1.0, "meta": {"trace": tname, "split": "val", "gate_q_pct": q, "err_std": 0.13, "seed": 42, "prof_ovh_min": 1.0, "label": f"prof_q{q}_e13"}})

            rng42 = np.random.default_rng(42 + q + (0 if tname == "helios" else 1000))
            prof_rt42 = np.where(pmask_test, np.maximum(1.0 / 3600.0, cfg["test_true_hr"] + rng42.normal(0.0, 0.13 * cfg["test_true_hr"])), cfg["test_tw"])
            for ovh in PROF_OVH_MIN:
                for a in BASE_ALPHA_GRID:
                    tasks.append({"df_tag": cfg["df_tag"], "df_path": cfg["df_path"], "cluster_size": cfg["csize"], "factor": float(a * cfg["scale"]), "pred_arr": prof_rt42, "profile_mask": pmask_test, "prof_ovh_min": ovh, "meta": {"trace": tname, "split": "test", "gate_q_pct": q, "err_std": 0.13, "seed": 42, "prof_ovh_min": ovh, "label": f"prof_q{q}_e13"}})

            if q in (10, 100):
                for sd in (123, 2026):
                    rng_s = np.random.default_rng(sd + q + (0 if tname == "helios" else 1000))
                    prof_rt_s = np.where(pmask_test, np.maximum(1.0 / 3600.0, cfg["test_true_hr"] + rng_s.normal(0.0, 0.13 * cfg["test_true_hr"])), cfg["test_tw"])
                    for ovh in (1.0, 2.0):
                        for a in BASE_ALPHA_GRID:
                            tasks.append({"df_tag": cfg["df_tag"], "df_path": cfg["df_path"], "cluster_size": cfg["csize"], "factor": float(a * cfg["scale"]), "pred_arr": prof_rt_s, "profile_mask": pmask_test, "prof_ovh_min": ovh, "meta": {"trace": tname, "split": "test", "gate_q_pct": q, "err_std": 0.13, "seed": sd, "prof_ovh_min": ovh, "label": f"prof_q{q}_e13"}})
                rng_25 = np.random.default_rng(42 + q + 500 + (0 if tname == "helios" else 1000))
                prof_rt_25 = np.where(pmask_test, np.maximum(1.0 / 3600.0, cfg["test_true_hr"] + rng_25.normal(0.0, 0.25 * cfg["test_true_hr"])), cfg["test_tw"])
                for ovh in (1.0, 2.0):
                    for a in BASE_ALPHA_GRID:
                        tasks.append({"df_tag": cfg["df_tag"], "df_path": cfg["df_path"], "cluster_size": cfg["csize"], "factor": float(a * cfg["scale"]), "pred_arr": prof_rt_25, "profile_mask": pmask_test, "prof_ovh_min": ovh, "meta": {"trace": tname, "split": "test", "gate_q_pct": q, "err_std": 0.25, "seed": 42, "prof_ovh_min": ovh, "label": f"prof_q{q}_e25"}})

    print(f"[Module A] Submitting {len(tasks)} causal micro-profiling simulations across {MAX_WORKERS} workers...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        rows = list(pool.map(_sim_worker, tasks))
    df = pd.DataFrame(rows)

    for tname in traces:
        for sp in ("val", "test"):
            m = (df["trace"] == tname) & (df["split"] == sp)
            nw = df[m & (df["label"] == "no_wait")].iloc[0]
            c0, j0 = float(nw["total_cloud_cost"]), float(nw["avg_jct_hr"])
            df.loc[m, "cloud_savings_pct"] = 100.0 * (c0 - df.loc[m, "total_cloud_cost"]) / c0
            df.loc[m, "net_savings_with_prof_pct"] = 100.0 * (c0 - df.loc[m, "total_billed_with_prof_cost"]) / c0
            df.loc[m, "jct_increase_pct"] = 100.0 * (df.loc[m, "avg_jct_hr"] - j0) / j0
    df.to_csv(RESULTS_DIR / "a_micro_profiling_full_sweeps.csv", index=False)

    sum_rows = []
    df_val_all = df[(df["split"] == "val") & (df["label"] != "no_wait")]
    df_test_all = df[(df["split"] == "test") & (df["label"] != "no_wait")]
    for (tname, label, q, err_std, sd, ovh), sub in df_test_all.groupby(
        ["trace", "label", "gate_q_pct", "err_std", "seed", "prof_ovh_min"], as_index=False
    ):
        ev2_c = evaluate_envelope_under_cap(sub, 2.0, cost_col="cloud_savings_pct")
        ev5_c = evaluate_envelope_under_cap(sub, 5.0, cost_col="cloud_savings_pct")
        ev2_n = evaluate_envelope_under_cap(sub, 2.0, cost_col="net_savings_with_prof_pct")
        ev5_n = evaluate_envelope_under_cap(sub, 5.0, cost_col="net_savings_with_prof_pct")

        # Pair with corresponding validation curve (q=0 -> tweedie_q0 val, q>0 -> prof_q{q}_e13 val @ ovh=1m)
        val_lbl = "tweedie_q0" if q == 0 else f"prof_q{q}_e13"
        val_sub = df_val_all[(df_val_all["trace"] == tname) & (df_val_all["label"] == val_lbl)]
        vf2 = evaluate_val_frozen_policy(val_sub, sub, 2.0, cost_col="net_savings_with_prof_pct")
        vf5 = evaluate_val_frozen_policy(val_sub, sub, 5.0, cost_col="net_savings_with_prof_pct")

        nw_c0 = float(df[(df["trace"] == tname) & (df["split"] == "test") & (df["label"] == "no_wait")]["total_cloud_cost"].iloc[0])
        sum_rows.append(
            {
                "trace": tname,
                "label": label,
                "gate_q_pct": int(q),
                "err_std": float(err_std),
                "seed": int(sd),
                "prof_ovh_min": float(ovh),
                "regime_kind": "baseline_no_prof" if q == 0 else ("zero_ovh_upper_bound" if ovh == 0.0 else "causal_probe"),
                "profiled_pct": float(100.0 * sub["profiled_jobs"].iloc[0] / sub["scored_jobs"].iloc[0]),
                "prof_cost_pct_of_nowait": float(100.0 * sub["profiling_cost"].iloc[0] / nw_c0),
                "pareto_cloud_2pct": ev2_c["pareto_interp_pct"],
                "pareto_net_2pct": ev2_n["pareto_interp_pct"],
                "valfrozen_net_2pct": vf2["test_valfrozen_sav_pct"],
                "valfrozen_jct_2pct": vf2["test_valfrozen_jct_pct"],
                "pareto_cloud_5pct": ev5_c["pareto_interp_pct"],
                "pareto_net_5pct": ev5_n["pareto_interp_pct"],
                "valfrozen_net_5pct": vf5["test_valfrozen_sav_pct"],
                "valfrozen_jct_5pct": vf5["test_valfrozen_jct_pct"],
            }
        )
    pd.DataFrame(sum_rows).to_csv(RESULTS_DIR / "a_micro_profiling_summary.csv", index=False)
    elapsed = time.perf_counter() - t_start
    (RESULTS_DIR / "a_micro_profiling_protocol.json").write_text(
        json.dumps({"elapsed_sec": elapsed, "n_sims": len(tasks)}, indent=2), encoding="utf-8"
    )
    print(f"[Module A DONE] Elapsed {elapsed:.1f}s")


if __name__ == "__main__":
    main()
