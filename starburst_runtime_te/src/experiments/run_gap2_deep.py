"""Deep Gap 2 verification: Cost-gated selective Hybrid Star-Wait & realistic preemption stress tests."""

from __future__ import annotations

import concurrent.futures
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import HELIOS_SPLITS_DIR as SPLITS_DIR, PROJECT_ROOT as ROOT, RESULTS_DIR  # noqa: E402
from core.sim_runner import build_jobs_from_df, run_hybrid_star_sim, run_native_sim  # noqa: E402
from experiments.run_experiments import (  # noqa: E402
    BASE_ALPHA_GRID,
    STAR_GRID,
    WARMUP_JOBS,
    _monotone_pareto_interp,
)

TOP_Q_GRID = [10, 20, 30]
INIT_RATIO_GRID = [0.1, 0.25, 0.5]
NONPREEMPT_FRACS = [0.0, 0.25, 0.50, 0.75, 1.0]
NONPREEMPT_SEEDS_P50 = [42, 123, 2026]
OVERHEAD_REGIMES = [
    ("ideal", 0.0, 0.0),
    ("moderate_2m_1m", 2.0, 1.0),
    ("heavy_5m_2m", 5.0, 2.0),
]
STRESS_CLUSTER_SIZES = [48, 64, 80]

_RAW_CACHE: Dict[str, pd.DataFrame] = {}


def _get_raw(split_name: str) -> pd.DataFrame:
    if split_name not in _RAW_CACHE:
        _RAW_CACHE[split_name] = pd.read_csv(SPLITS_DIR / split_name / "cluster_log.csv")
    return _RAW_CACHE[split_name]


def _sim_worker(task: Dict[str, Any]) -> Dict[str, Any]:
    split_name = str(task["split"])
    raw_df = _get_raw(split_name)
    pred_arr = task.get("pred_arr")
    jobs = build_jobs_from_df(raw_df, pred_runtime_hr=pred_arr)

    mode = str(task["mode"])
    cluster_size = int(task["cluster_size"])
    factor = float(task["factor"])
    if mode == "hybrid":
        np_mask = task.get("non_preemptible_mask")
        res = run_hybrid_star_sim(
            jobs=jobs,
            cluster_size=cluster_size,
            beta=factor,
            init_alpha=float(task["init_ratio"]) * factor,
            preempt_cloud_ratio=3.0,
            long_job_thres=0.25,
            preempt_overhead_hr=float(task.get("ovh_base_min", 0.0)) / 60.0,
            preempt_overhead_per_gpu_hr=float(task.get("ovh_gpu_min", 0.0)) / 60.0,
            cost_gate_threshold=float(task.get("cost_gate", 0.0)),
            non_preemptible_mask=np_mask,
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=8,
            cpus_per_node=48,
        )
    else:
        res = run_native_sim(
            jobs=jobs,
            cluster_size=cluster_size,
            waiting_policy_name=str(task["wp_name"]),
            waiting_factor=factor,
            preempt_cloud_ratio=float(task.get("preempt_ratio", -1.0)),
            long_job_thres=float(task.get("long_thres", -1.0)),
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=8,
            cpus_per_node=48,
            quiet=True,
        )

    st = res["summary_stats"]
    out = dict(task.get("meta", {}))
    out.update(
        {
            "split": split_name,
            "policy": str(task["policy"]),
            "cluster_size": cluster_size,
            "factor": factor,
            "total_cloud_cost": float(st["total_cloud_cost"]),
            "avg_cloud_cost": float(st["avg_cloud_cost"]),
            "avg_jct_hr": float(st["avg_jct"]),
            "p90_jct_hr": float(st["90_jct"]),
            "p99_jct_hr": float(st["99_jct"]),
            "cluster_utilization": float(st["cluster_utilization"]),
            "scored_jobs": int(st["scored_jobs"]),
            "cloud_jobs": int(st["cloud_jobs"]),
            "cloud_job_fraction": float(st["cloud_job_fraction"]),
            "preempted_jobs": int(st["preempted_jobs"]),
            "non_preemptible_cloud_jobs": int(st.get("non_preemptible_cloud_jobs", 0)),
        }
    )
    return out


def _add_rel(df: pd.DataFrame, nw_cost_map: Dict[int, float], nw_jct_map: Dict[int, float]) -> pd.DataFrame:
    out = df.copy()
    bc = out["cluster_size"].map(nw_cost_map)
    bj = out["cluster_size"].map(nw_jct_map)
    out["cost_savings_pct"] = 100.0 * (bc - out["total_cloud_cost"]) / bc
    out["jct_increase_pct"] = 100.0 * (out["avg_jct_hr"] - bj) / bj
    return out


def main() -> None:
    t0 = time.time()
    print("[Gap2] Loading Helios predictions and Gap 1 power-law configuration...")
    raw_val = _get_raw("validation")
    raw_test = _get_raw("test")
    df_val_pred = pd.read_csv(RESULTS_DIR / "val_predictions_deep.csv")
    df_test_pred = pd.read_csv(RESULTS_DIR / "test_predictions_deep.csv")
    df_val_base = pd.read_csv(RESULTS_DIR / "val_pareto.csv")
    df_test_base = pd.read_csv(RESULTS_DIR / "test_pareto.csv")
    gap1_proto = json.loads((RESULTS_DIR / "gap1_deep_protocol.json").read_text(encoding="utf-8"))

    assert np.array_equal(raw_val["job_id"].to_numpy(), df_val_pred["job_id"].to_numpy())
    assert np.array_equal(raw_test["job_id"].to_numpy(), df_test_pred["job_id"].to_numpy())

    w_val = raw_val["gpu_num"].to_numpy(dtype=np.float64) + raw_val["cpu_num"].to_numpy(dtype=np.float64) / 53.0
    w_test = raw_test["gpu_num"].to_numpy(dtype=np.float64) + raw_test["cpu_num"].to_numpy(dtype=np.float64) / 53.0
    total_val_cost = float(np.sum(w_val * (raw_val["duration"].to_numpy(dtype=np.float64) / 3600.0)))

    gamma_log = float(gap1_proto["best_gamma_by_base"]["catboost_log"])
    raw_log_v = np.clip(df_val_pred["pred_catboost_log_hr"].to_numpy(dtype=np.float64), 1e-4, 240.0) ** gamma_log
    scale_log_pow = total_val_cost / float(np.sum(w_val * raw_log_v))
    val_log_pow = raw_log_v * scale_log_pow
    test_log_pow = (np.clip(df_test_pred["pred_catboost_log_hr"].to_numpy(dtype=np.float64), 1e-4, 240.0) ** gamma_log) * scale_log_pow

    preds_val: Dict[str, np.ndarray] = {
        "hist": df_val_pred["pred_hist_mean_hr"].to_numpy(dtype=np.float64),
        "tweedie": df_val_pred["pred_catboost_tweedie_hr"].to_numpy(dtype=np.float64),
        "log_pow": val_log_pow,
    }
    preds_test: Dict[str, np.ndarray] = {
        "hist": df_test_pred["pred_hist_mean_hr"].to_numpy(dtype=np.float64),
        "tweedie": df_test_pred["pred_catboost_tweedie_hr"].to_numpy(dtype=np.float64),
        "log_pow": test_log_pow,
    }

    val_nw = df_val_base[df_val_base["policy"] == "no_wait"].iloc[0]
    test64_nw = df_test_base[df_test_base["policy"] == "no_wait"].iloc[0]

    max_workers = min(6, os.cpu_count() or 4)

    # ------------------------------------------------------------------
    # Study 2A: Cost-gated selective Hybrid Star-Wait tuning on validation
    # ------------------------------------------------------------------
    val_tasks: List[Dict[str, Any]] = []
    tau_lookup: Dict[Tuple[str, int], float] = {}
    for bname, pval in preds_val.items():
        est_cost_v = w_val * pval
        for q in TOP_Q_GRID:
            tau = float(np.percentile(est_cost_v, 100 - q))
            tau_lookup[(bname, q)] = tau
            for ir in INIT_RATIO_GRID:
                for b in STAR_GRID:
                    val_tasks.append(
                        {
                            "split": "validation",
                            "mode": "hybrid",
                            "policy": f"sel_{bname}_q{q}_r{ir}",
                            "cluster_size": 64,
                            "factor": float(b),
                            "init_ratio": float(ir),
                            "cost_gate": tau,
                            "pred_arr": pval,
                            "meta": {"base": bname, "top_q_pct": q, "init_ratio": ir, "tau": tau},
                        }
                    )

    print(f"[Gap2-2A] Running {len(val_tasks)} validation selective-gating tuning sims on {max_workers} workers...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as ex:
        val_rows = list(ex.map(_sim_worker, val_tasks))
    df_val_sel = _add_rel(
        pd.DataFrame(val_rows),
        {64: float(val_nw["total_cloud_cost"])},
        {64: float(val_nw["avg_jct_hr"])},
    )

    val_tuning_rows: List[Dict[str, Any]] = []
    best_sel_cfg: Dict[str, Dict[str, Any]] = {}
    for bname in ("hist", "tweedie", "log_pow"):
        best_sc = -1e9
        best_cfg: Dict[str, Any] = {}
        for q in TOP_Q_GRID:
            tau = tau_lookup[(bname, q)]
            trig_test = float(np.mean((preds_test[bname] > 0.25) & ((w_test * preds_test[bname]) >= tau)))
            trig_ungated = float(np.mean(preds_test[bname] > 0.25))
            for ir in INIT_RATIO_GRID:
                sub = df_val_sel[df_val_sel["policy"] == f"sel_{bname}_q{q}_r{ir}"]
                it = _monotone_pareto_interp(sub, [2.0, 5.0])
                sc = 0.5 * (it[2.0] + it[5.0])
                rec = {
                    "base": bname,
                    "top_q_pct": int(q),
                    "init_ratio": float(ir),
                    "cost_gate_tau": tau,
                    "test_trigger_pct": 100.0 * trig_test,
                    "ungated_test_trigger_pct": 100.0 * trig_ungated,
                    "val_sav_2pct": float(it[2.0]),
                    "val_sav_5pct": float(it[5.0]),
                    "val_mean_2_5_sav": float(sc),
                }
                val_tuning_rows.append(rec)
                if sc > best_sc:
                    best_sc = sc
                    best_cfg = rec
        best_sel_cfg[bname] = best_cfg

    pd.DataFrame(val_tuning_rows).to_csv(RESULTS_DIR / "gap2_selective_val_tuning.csv", index=False)
    print("[Gap2-2A] Best selective configs from validation:\n", pd.DataFrame(best_sel_cfg.values()).to_string(index=False))

    # Test Pareto for the 3 selective configs on 64 nodes
    test_2a_tasks: List[Dict[str, Any]] = []
    sel_name_map = {
        "hist": "selective_hybrid_hist",
        "tweedie": "selective_hybrid_tweedie",
        "log_pow": "selective_hybrid_log_pow",
    }
    for bname, sel_pol in sel_name_map.items():
        cfg = best_sel_cfg[bname]
        for b in STAR_GRID:
            test_2a_tasks.append(
                {
                    "split": "test",
                    "mode": "hybrid",
                    "policy": sel_pol,
                    "cluster_size": 64,
                    "factor": float(b),
                    "init_ratio": float(cfg["init_ratio"]),
                    "cost_gate": float(cfg["cost_gate_tau"]),
                    "pred_arr": preds_test[bname],
                    "meta": {"top_q_pct": cfg["top_q_pct"], "init_ratio": cfg["init_ratio"], "cost_gate_tau": cfg["cost_gate_tau"]},
                }
            )

    print(f"[Gap2-2A] Running {len(test_2a_tasks)} test selective Pareto sims...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as ex:
        test_2a_rows = list(ex.map(_sim_worker, test_2a_tasks))
    df_test_2a = _add_rel(
        pd.DataFrame(test_2a_rows),
        {64: float(test64_nw["total_cloud_cost"])},
        {64: float(test64_nw["avg_jct_hr"])},
    )

    # Combine with baselines from test_pareto / preemption_overhead_pareto
    keep_base = df_test_base[
        df_test_base["policy"].isin(["no_wait", "star_wait", "hybrid_star_hist", "hybrid_star_cb", "catboost_tweedie", "oracle_compute"])
    ].copy()
    pre_path = RESULTS_DIR / "preemption_overhead_pareto.csv"
    if pre_path.exists():
        pre_df = pd.read_csv(pre_path)
        hst = pre_df[(pre_df["policy"] == "hybrid_star_tweedie") & (pre_df["overhead_min"] == 0.0)].copy()
        keep_base = pd.concat([keep_base, hst], ignore_index=True)

    df_2a_all = pd.concat([keep_base, df_test_2a], ignore_index=True)
    df_2a_all.to_csv(RESULTS_DIR / "gap2_selective_pareto.csv", index=False)

    matched_2a: List[Dict[str, Any]] = []
    ora_2a = _monotone_pareto_interp(df_2a_all[df_2a_all["policy"] == "oracle_compute"], [1.0, 2.0, 5.0, 10.0])
    for pol in df_2a_all["policy"].unique():
        if pol == "no_wait":
            continue
        it = _monotone_pareto_interp(df_2a_all[df_2a_all["policy"] == pol], [1.0, 2.0, 5.0, 10.0])
        matched_2a.append(
            {
                "policy": pol,
                "sav_at_1pct_jct": float(it[1.0]),
                "sav_at_2pct_jct": float(it[2.0]),
                "sav_at_5pct_jct": float(it[5.0]),
                "sav_at_10pct_jct": float(it[10.0]),
                "oracle_retention_2pct": float(100.0 * it[2.0] / ora_2a[2.0]),
                "oracle_retention_5pct": float(100.0 * it[5.0] / ora_2a[5.0]),
            }
        )
    df_matched_2a = pd.DataFrame(matched_2a).sort_values("sav_at_5pct_jct", ascending=False)
    df_matched_2a.to_csv(RESULTS_DIR / "gap2_selective_matched_jct.csv", index=False)
    print("[Gap2-2A] Test Selective Matched-JCT:\n", df_matched_2a.to_string(index=False))

    # ------------------------------------------------------------------
    # Study 2B-1: Partial non-preemptible workloads on 64-node test
    # ------------------------------------------------------------------
    n_test = len(raw_test)
    np_specs: List[Tuple[float, int, np.ndarray]] = []
    for p in NONPREEMPT_FRACS:
        seeds = NONPREEMPT_SEEDS_P50 if abs(p - 0.50) < 1e-9 else [42]
        for sd in seeds:
            rng = np.random.default_rng(sd)
            mask = rng.random(n_test) < p
            np_specs.append((float(p), int(sd), mask))

    np_tasks: List[Dict[str, Any]] = []
    for p, sd, mask in np_specs:
        for pol, bname, ir, tau in (
            ("star_wait", None, 0.0, 0.0),
            ("selective_hybrid_hist", "hist", best_sel_cfg["hist"]["init_ratio"], best_sel_cfg["hist"]["cost_gate_tau"]),
            ("selective_hybrid_tweedie", "tweedie", best_sel_cfg["tweedie"]["init_ratio"], best_sel_cfg["tweedie"]["cost_gate_tau"]),
        ):
            for b in STAR_GRID:
                np_tasks.append(
                    {
                        "split": "test",
                        "mode": "hybrid",
                        "policy": pol,
                        "cluster_size": 64,
                        "factor": float(b),
                        "init_ratio": float(ir),
                        "cost_gate": float(tau),
                        "pred_arr": preds_test[bname] if bname else None,
                        "non_preemptible_mask": mask,
                        "meta": {"p_nonpreempt": p, "seed": sd},
                    }
                )

    print(f"[Gap2-2B1] Running {len(np_tasks)} non-preemptible mask sims on {max_workers} workers...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as ex:
        np_rows = list(ex.map(_sim_worker, np_tasks))
    df_np = _add_rel(
        pd.DataFrame(np_rows),
        {64: float(test64_nw["total_cloud_cost"])},
        {64: float(test64_nw["avg_jct_hr"])},
    )

    np_summary_rows: List[Dict[str, Any]] = []
    tw_it = _monotone_pareto_interp(df_test_base[df_test_base["policy"] == "catboost_tweedie"], [2.0, 5.0])
    ora_it = _monotone_pareto_interp(df_test_base[df_test_base["policy"] == "oracle_compute"], [2.0, 5.0])

    for p, sd, _ in np_specs:
        for pol in ("star_wait", "selective_hybrid_hist", "selective_hybrid_tweedie"):
            sub = df_np[(df_np["policy"] == pol) & (df_np["p_nonpreempt"] == p) & (df_np["seed"] == sd)]
            it = _monotone_pareto_interp(sub, [2.0, 5.0])
            np_summary_rows.append(
                {
                    "p_nonpreempt": p,
                    "seed": sd,
                    "policy": pol,
                    "sav_at_2pct_jct": float(it[2.0]),
                    "sav_at_5pct_jct": float(it[5.0]),
                    "mean_preempted_jobs": float(sub["preempted_jobs"].mean()),
                }
            )
        # Invariant Compute-Wait references (0 preemptions)
        for pol_ref, it_ref in (("catboost_tweedie", tw_it), ("oracle_compute", ora_it)):
            if sd == 42:
                np_summary_rows.append(
                    {
                        "p_nonpreempt": p,
                        "seed": sd,
                        "policy": pol_ref,
                        "sav_at_2pct_jct": float(it_ref[2.0]),
                        "sav_at_5pct_jct": float(it_ref[5.0]),
                        "mean_preempted_jobs": 0.0,
                    }
                )

    df_np_sum = pd.DataFrame(np_summary_rows)
    df_np_sum.to_csv(RESULTS_DIR / "gap2_nonpreemptible_summary.csv", index=False)
    print("[Gap2-2B1] Non-preemptible summary (seed=42):\n", df_np_sum[df_np_sum["seed"] == 42].to_string(index=False))

    # ------------------------------------------------------------------
    # Study 2B-2: GPU-scaled preemption overhead across {48, 64, 80} nodes
    # ------------------------------------------------------------------
    scale_tasks: List[Dict[str, Any]] = []
    for cs in STRESS_CLUSTER_SIZES:
        scale_tasks.append(
            {
                "split": "test",
                "mode": "native",
                "wp_name": "zero",
                "policy": "no_wait",
                "cluster_size": cs,
                "factor": 1.0,
                "meta": {"regime": "baseline", "ovh_base_min": 0.0, "ovh_gpu_min": 0.0},
            }
        )
        for a in BASE_ALPHA_GRID:
            scale_tasks.append(
                {
                    "split": "test",
                    "mode": "native",
                    "wp_name": "linear_cost",
                    "policy": "oracle_compute",
                    "cluster_size": cs,
                    "factor": float(a),
                    "meta": {"regime": "zero_preempt", "ovh_base_min": 0.0, "ovh_gpu_min": 0.0},
                }
            )
            scale_tasks.append(
                {
                    "split": "test",
                    "mode": "native",
                    "wp_name": "pred_linear_cost",
                    "policy": "catboost_tweedie",
                    "cluster_size": cs,
                    "factor": float(a),
                    "pred_arr": preds_test["tweedie"],
                    "meta": {"regime": "zero_preempt", "ovh_base_min": 0.0, "ovh_gpu_min": 0.0},
                }
            )
        for reg_name, base_m, gpu_m in OVERHEAD_REGIMES:
            for pol, bname, ir, tau in (
                ("star_wait", None, 0.0, 0.0),
                ("selective_hybrid_hist", "hist", best_sel_cfg["hist"]["init_ratio"], best_sel_cfg["hist"]["cost_gate_tau"]),
                ("selective_hybrid_tweedie", "tweedie", best_sel_cfg["tweedie"]["init_ratio"], best_sel_cfg["tweedie"]["cost_gate_tau"]),
            ):
                for b in STAR_GRID:
                    scale_tasks.append(
                        {
                            "split": "test",
                            "mode": "hybrid",
                            "policy": pol,
                            "cluster_size": cs,
                            "factor": float(b),
                            "init_ratio": float(ir),
                            "cost_gate": float(tau),
                            "pred_arr": preds_test[bname] if bname else None,
                            "ovh_base_min": float(base_m),
                            "ovh_gpu_min": float(gpu_m),
                            "meta": {"regime": reg_name, "ovh_base_min": base_m, "ovh_gpu_min": gpu_m},
                        }
                    )

    print(f"[Gap2-2B2] Running {len(scale_tasks)} GPU-scaled overhead x cluster-size sims on {max_workers} workers...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as ex:
        scale_rows = list(ex.map(_sim_worker, scale_tasks))
    df_scale_raw = pd.DataFrame(scale_rows)
    nw_rows = df_scale_raw[df_scale_raw["policy"] == "no_wait"].set_index("cluster_size")
    nw_cost_map = {int(k): float(v) for k, v in nw_rows["total_cloud_cost"].items()}
    nw_jct_map = {int(k): float(v) for k, v in nw_rows["avg_jct_hr"].items()}
    df_scale_rel = _add_rel(df_scale_raw, nw_cost_map, nw_jct_map)

    ovh_summary_rows: List[Dict[str, Any]] = []
    for cs in STRESS_CLUSTER_SIZES:
        for pol in ("oracle_compute", "catboost_tweedie"):
            sub = df_scale_rel[(df_scale_rel["cluster_size"] == cs) & (df_scale_rel["policy"] == pol)]
            it = _monotone_pareto_interp(sub, [2.0, 5.0])
            ovh_summary_rows.append(
                {
                    "cluster_size": cs,
                    "regime": "zero_preempt",
                    "ovh_base_min": 0.0,
                    "ovh_gpu_min": 0.0,
                    "policy": pol,
                    "sav_at_2pct_jct": float(it[2.0]),
                    "sav_at_5pct_jct": float(it[5.0]),
                }
            )
        for reg_name, base_m, gpu_m in OVERHEAD_REGIMES:
            for pol in ("star_wait", "selective_hybrid_hist", "selective_hybrid_tweedie"):
                sub = df_scale_rel[
                    (df_scale_rel["cluster_size"] == cs)
                    & (df_scale_rel["regime"] == reg_name)
                    & (df_scale_rel["policy"] == pol)
                ]
                it = _monotone_pareto_interp(sub, [2.0, 5.0])
                ovh_summary_rows.append(
                    {
                        "cluster_size": cs,
                        "regime": reg_name,
                        "ovh_base_min": base_m,
                        "ovh_gpu_min": gpu_m,
                        "policy": pol,
                        "sav_at_2pct_jct": float(it[2.0]),
                        "sav_at_5pct_jct": float(it[5.0]),
                    }
                )

    df_ovh_sum = pd.DataFrame(ovh_summary_rows)
    df_ovh_sum.to_csv(RESULTS_DIR / "gap2_gpu_scaled_overhead.csv", index=False)

    protocol = {
        "best_selective_cfg": best_sel_cfg,
        "nonpreempt_fracs": NONPREEMPT_FRACS,
        "nonpreempt_p50_seeds": NONPREEMPT_SEEDS_P50,
        "overhead_regimes": OVERHEAD_REGIMES,
        "stress_cluster_sizes": STRESS_CLUSTER_SIZES,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    with open(RESULTS_DIR / "gap2_deep_protocol.json", "w", encoding="utf-8") as f:
        json.dump(protocol, f, indent=2)

    print("[Gap2-2B2] GPU-Scaled Overhead Summary:\n", df_ovh_sum.to_string(index=False))
    print(f"[Gap2] All studies finished in {protocol['elapsed_sec']}s")


if __name__ == "__main__":
    main()
