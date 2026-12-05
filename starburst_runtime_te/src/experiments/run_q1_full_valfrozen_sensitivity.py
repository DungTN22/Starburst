"""Q1 Deep Verification Suite:
  1. Complete Val-Frozen Multi-Load Evaluation (ALL 3 policies: tweedie_no_pull,
     star_wait_ckpt_res, adaptive_pull_tweedie_15m) across ALL 6 cluster sizes
     (Helios 48/64/80n, Philly 28/36/44n) under realistic VM + 2m boot + 2m+1m/GPU.
  2. Hyperparameter Sensitivity Analysis for Adaptive Pull Gate on Helios 64n
     (min_cloud_age in {5, 10, 15, 20} min; np_share_thresh in {0.15, 0.25, 0.35};
      adaptive_ovh_mult in {1.5, 2.5, 3.5}).
  3. Stochastic Checkpoint-Resume Failure Stress (0%, 2%, 5%, 10% failure with
     atomic rollback) on Helios 64n VM + 2m boot + 2m+1m/GPU.
  4. Detailed p50/p95/p99 CPU Inference Latency + Min-Heap Update Benchmark.
"""
from __future__ import annotations

import heapq
import json
import os
import pickle
import platform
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

from core.eval_utils import evaluate_envelope_under_cap  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR, RESULTS_DIR  # noqa: E402
from core.sim_runner import align_predictions_by_id, build_jobs_from_df  # noqa: E402
from experiments.run_experiments import WARMUP_JOBS  # noqa: E402
from experiments.run_module_j_ablation import run_star_wait_ckpt_resume_sim  # noqa: E402
from experiments.run_pull_migration_proto import run_pull_on_free_sim  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def _make_corr_np_mask(df: pd.DataFrame, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return (
        (df["gpu_num"].to_numpy() >= 4)
        | (df["node_num"].to_numpy() > 1)
        | ((df["gpu_num"].to_numpy() == 2) & (rng.random(len(df)) < 0.45))
    )


def _worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    kind = str(task["kind"])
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
            pull_priority="pred_rem_cost",
            preempt_overhead_hr=float(task.get("ovh_base_hr", 0.0)),
            preempt_overhead_per_gpu_hr=float(task.get("ovh_gpu_hr", 0.0)),
            cloud_boot_delay_hr=float(task.get("boot_hr", 0.0)),
            vm_discrete_rounding=bool(task.get("vm_round", False)),
            non_preemptible_mask=task.get("np_mask"),
            warmup_jobs=WARMUP_JOBS,
            adaptive_pull_guard=bool(task.get("adaptive_guard", False)),
            np_share_thresh=float(task.get("np_thresh", 0.25)),
            adaptive_ovh_mult=float(task.get("ovh_mult", 2.5)),
            resume_fail_prob=float(task.get("fail_prob", 0.0)),
            resume_fail_seed=int(task.get("fail_seed", 42)),
        )
    return {**task["meta"], "factor": float(task["factor"]), **res}


def benchmark_detailed_latency() -> Dict[str, Any]:
    """Measure p50/p95/p99 CPU latency for CatBoost-Tweedie inference and min-heap updates."""
    from catboost import CatBoostRegressor

    with open(RESULTS_DIR / "helios_causal_features.pkl", "rb") as f:
        feat = pickle.load(f)
    num_cols = [
        c for c in feat.select_dtypes(include=[np.number]).columns
        if c not in ("duration", "runtime_hr", "true_runtime_hr", "job_id")
    ][:20]
    X = feat[num_cols].fillna(0.0).to_numpy(dtype=np.float32)
    y = np.maximum(0.01, np.random.default_rng(42).lognormal(0.0, 1.5, size=len(X)))

    model = CatBoostRegressor(
        loss_function="Tweedie:variance_power=1.5",
        iterations=400, depth=6, learning_rate=0.05, verbose=0, thread_count=1, random_seed=42,
    )
    model.fit(X[:15000], y[:15000])

    n_trials = 1000
    single_ms = []
    for i in range(n_trials):
        t0 = time.perf_counter()
        _ = model.predict(X[15000 + i : 15001 + i])
        single_ms.append(1000.0 * (time.perf_counter() - t0))

    t1 = time.perf_counter()
    _ = model.predict(X[15000 : 15000 + n_trials])
    batch_ms_per_job = 1000.0 * (time.perf_counter() - t1) / n_trials

    # Min-heap causal feature update latency (10,000 events)
    rng = np.random.default_rng(42)
    h: List[tuple] = []
    t_sub = 0.0
    t_mh0 = time.perf_counter()
    for i in range(10000):
        t_sub += float(rng.exponential(10.0))
        while h and h[0][0] < t_sub:
            heapq.heappop(h)
        heapq.heappush(h, (t_sub + float(rng.exponential(120.0)), i))
    mh_us = 1e6 * (time.perf_counter() - t_mh0) / 10000.0

    return {
        "cpu": platform.processor(),
        "cores": os.cpu_count(),
        "threads": 1,
        "n_features": len(num_cols),
        "iterations": 400,
        "depth": 6,
        "n_single_trials": n_trials,
        "single_job_mean_ms": round(float(np.mean(single_ms)), 4),
        "single_job_p50_ms": round(float(np.percentile(single_ms, 50)), 4),
        "single_job_p95_ms": round(float(np.percentile(single_ms, 95)), 4),
        "single_job_p99_ms": round(float(np.percentile(single_ms, 99)), 4),
        "batch_1000_ms_per_job": round(float(batch_ms_per_job), 5),
        "min_heap_update_us_per_job": round(float(mh_us), 3),
    }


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

    alpha_grid = [0.0, 0.003, 0.01, 0.02, 0.04, 0.08, 0.16, 0.32, 0.64]
    beta_grid = [0.0, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6]

    tasks: List[Dict[str, Any]] = []

    def _add_block(
        suite: str, trace: str, split: str, cs: int, regime: str,
        df_tag: str, df_path: Path, pred_arr: np.ndarray, scale: float, gate: float,
        np_mask: Optional[np.ndarray], policies: List[str],
        min_age_hr: float = 0.25, np_thresh: float = 0.25, ovh_mult: float = 2.5, fail_prob: float = 0.0,
    ) -> None:
        meta_base = {"suite": suite, "trace": trace, "split": split, "cluster_size": cs, "regime": regime}
        tasks.append({
            "kind": "pull", "df_tag": df_tag, "df_path": str(df_path), "pred_arr": pred_arr,
            "cluster_size": cs, "factor": 0.0, "init_alpha": 0.0, "cost_gate": 1e18, "min_age_hr": 1e9,
            "vm_round": True, "boot_hr": 2/60, "ovh_base_hr": 0.0, "ovh_gpu_hr": 0.0,
            "np_mask": np_mask, "adaptive_guard": False,
            "meta": {**meta_base, "policy": "no_wait"},
        })
        for pol in policies:
            if pol == "star_wait_ckpt_res":
                for b in beta_grid:
                    tasks.append({
                        "kind": "star_wait_ckpt", "df_tag": df_tag, "df_path": str(df_path), "pred_arr": None,
                        "cluster_size": cs, "factor": b, "vm_round": True, "boot_hr": 2/60,
                        "ovh_base_hr": 2/60, "ovh_gpu_hr": 1/60, "np_mask": np_mask,
                        "meta": {**meta_base, "policy": pol},
                    })
            else:
                for f in alpha_grid:
                    tasks.append({
                        "kind": "pull", "df_tag": df_tag, "df_path": str(df_path), "pred_arr": pred_arr,
                        "cluster_size": cs, "factor": f, "init_alpha": f * scale, "cost_gate": gate,
                        "min_age_hr": 1e9 if pol == "tweedie_no_pull" else min_age_hr,
                        "vm_round": True, "boot_hr": 2/60, "ovh_base_hr": 2/60, "ovh_gpu_hr": 1/60,
                        "np_mask": np_mask, "adaptive_guard": ("adaptive" in pol),
                        "np_thresh": np_thresh, "ovh_mult": ovh_mult, "fail_prob": fail_prob,
                        "meta": {**meta_base, "policy": pol},
                    })

    # 1. Complete Val-Frozen Multi-Load across ALL 6 cluster sizes (Val + Test, all 3 policies!)
    ml_pols = ["tweedie_no_pull", "star_wait_ckpt_res", "adaptive_pull_tweedie_15m"]
    for cs in [48, 64, 80]:
        for sp, dtag, dpath, pr in [("val", "h_val", h_val_path, h_tw_v), ("test", "h_test", h_test_path, h_tw_t)]:
            _add_block("ml_vf", "helios", sp, cs, "vm_boot2m_ovh2m1m", dtag, dpath, pr, tw_scale_h, tw_gate_h, None, ml_pols)
    for cs in [28, 36, 44]:
        for sp, dtag, dpath, pr in [("val", "p_val", p_val_path, p_tw_v), ("test", "p_test", p_test_path, p_tw_t)]:
            _add_block("ml_vf", "philly", sp, cs, "vm_boot2m_ovh2m1m", dtag, dpath, pr, 1.0, tw_gate_p, None, ml_pols)

    # 2. Sensitivity Analysis on Helios 64n (test): min_cloud_age, np_thresh/ovh_mult, resume_fail_prob
    h_np_t = _make_corr_np_mask(h_test_raw, 42)
    for age_m in [5, 10, 15, 20]:
        _add_block("sens_age", "helios", "test", 64, f"vm_age{age_m}m", "h_test", h_test_path, h_tw_t, tw_scale_h, tw_gate_h, None, ["adaptive_pull_tweedie"], min_age_hr=age_m/60.0)
    for nt in [0.15, 0.25, 0.35]:
        for om in [1.5, 2.5, 3.5]:
            _add_block("sens_guard", "helios", "test", 64, f"np34_nt{int(nt*100)}_om{int(om*10)}", "h_test", h_test_path, h_tw_t, tw_scale_h, tw_gate_h, h_np_t, ["adaptive_pull_tweedie"], np_thresh=nt, ovh_mult=om)
    for fp in [0.0, 0.02, 0.05, 0.10]:
        _add_block("sens_fail", "helios", "test", 64, f"vm_fail{int(fp*100)}pct", "h_test", h_test_path, h_tw_t, tw_scale_h, tw_gate_h, None, ["adaptive_pull_tweedie"], fail_prob=fp)

    print(f"[Q1 Deep Suite] Launching {len(tasks)} simulations across {MAX_WORKERS} workers...", flush=True)
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        rows = list(ex.map(_worker, tasks))

    df = pd.DataFrame(rows)
    nw_map = {}
    for _, r in df[df["policy"] == "no_wait"].iterrows():
        key = (r["suite"], r["trace"], r["split"], int(r["cluster_size"]), r["regime"])
        nw_map[key] = (float(r["total_cloud_cost"]), float(r["avg_jct_hr"]), float(r["p90_jct_hr"]))

    savs, jcts, nw_p90s = [], [], []
    for _, r in df.iterrows():
        key = (r["suite"], r["trace"], r["split"], int(r["cluster_size"]), r["regime"])
        c0, j0, p0 = nw_map[key]
        savs.append(100.0 * (1.0 - float(r["total_cloud_cost"]) / c0) if c0 > 0 else 0.0)
        jcts.append(100.0 * (float(r["avg_jct_hr"]) / j0 - 1.0) if j0 > 0 else 0.0)
        nw_p90s.append(p0)
    df["cost_savings_pct"] = savs
    df["jct_increase_pct"] = jcts
    df["no_wait_p90_hr"] = nw_p90s
    df.to_csv(RESULTS_DIR / "q1_deep_valfrozen_sensitivity_full.csv", index=False)

    # Summarize
    test_df = df[(df["split"] == "test") & (df["policy"] != "no_wait")]
    val_df = df[(df["split"] == "val") & (df["policy"] != "no_wait")]
    out_rows: List[Dict[str, Any]] = []

    for (suite, trace, cs, regime, pol), sub in test_df.groupby(["suite", "trace", "cluster_size", "regime", "policy"]):
        e2 = evaluate_envelope_under_cap(sub, 2.0)
        e5 = evaluate_envelope_under_cap(sub, 5.0)
        s2 = sub[sub["jct_increase_pct"] <= 2.0]
        s5 = sub[sub["jct_increase_pct"] <= 5.0]
        p2 = float(e2["pareto_interp_pct"]) if not pd.isna(e2["pareto_interp_pct"]) else (float(s2["cost_savings_pct"].max()) if len(s2) else 0.0)
        p5 = float(e5["pareto_interp_pct"]) if not pd.isna(e5["pareto_interp_pct"]) else (float(s5["cost_savings_pct"].max()) if len(s5) else 0.0)
        p90_2 = float(s2.loc[s2["cost_savings_pct"].idxmax(), "p90_jct_hr"]) if len(s2) else float(sub["no_wait_p90_hr"].iloc[0])
        p90_5 = float(s5.loc[s5["cost_savings_pct"].idxmax(), "p90_jct_hr"]) if len(s5) else float(sub["no_wait_p90_hr"].iloc[0])

        rec: Dict[str, Any] = {
            "suite": suite, "trace": trace, "cluster_size": int(cs), "regime": regime, "policy": pol,
            "pareto_2pct": round(p2, 2), "pareto_5pct": round(p5, 2),
            "p90_at_2pct_hr": round(p90_2, 2), "p90_at_5pct_hr": round(p90_5, 2),
            "vf2_sav": np.nan, "vf2_jct": np.nan, "vf5_sav": np.nan, "vf5_jct": np.nan,
        }
        vsub = val_df[(val_df["suite"] == suite) & (val_df["trace"] == trace) & (val_df["cluster_size"] == cs) & (val_df["regime"] == regime) & (val_df["policy"] == pol)]
        if len(vsub):
            for cap, ks, kj in [(2.0, "vf2_sav", "vf2_jct"), (5.0, "vf5_sav", "vf5_jct")]:
                vc = vsub[vsub["jct_increase_pct"] <= cap]
                best_f = float(vc.loc[vc["cost_savings_pct"].idxmax(), "factor"]) if len(vc) else float(vsub.loc[vsub["jct_increase_pct"].idxmin(), "factor"])
                tr = sub[np.isclose(sub["factor"], best_f)].iloc[0]
                rec[ks] = round(float(tr["cost_savings_pct"]), 2)
                rec[kj] = round(float(tr["jct_increase_pct"]), 2)
        out_rows.append(rec)

    sum_df = pd.DataFrame(out_rows)
    sum_df.to_csv(RESULTS_DIR / "q1_deep_valfrozen_sensitivity_summary.csv", index=False)

    lat = benchmark_detailed_latency()
    (RESULTS_DIR / "q1_inference_latency.json").write_text(json.dumps(lat, indent=2), encoding="utf-8")

    print(f"[Q1 Deep Suite] Completed in {time.perf_counter() - t0:.1f}s")
    print("\n=== 1. COMPLETE VAL-FROZEN MULTI-LOAD (VM+2m+2m1m) ===")
    print(sum_df[sum_df["suite"] == "ml_vf"][["trace", "cluster_size", "policy", "pareto_2pct", "vf2_sav", "vf2_jct", "vf5_sav", "vf5_jct"]].to_string(index=False))
    print("\n=== 2. SENSITIVITY (AGE / GUARD / RESUME FAILURE) ===")
    print(sum_df[sum_df["suite"] != "ml_vf"][["suite", "regime", "pareto_2pct", "pareto_5pct", "p90_at_5pct_hr"]].to_string(index=False))
    print("\n=== 3. DETAILED LATENCY ===")
    print(json.dumps(lat, indent=2))


if __name__ == "__main__":
    main()
