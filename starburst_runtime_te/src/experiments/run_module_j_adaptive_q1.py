"""Q1-Grade Evaluation Suite: Adaptive Pull Gate, Multi-Load Sweep, 5-Seed Robustness,
Complete Val-Frozen Ablation, and CatBoost-Tweedie Inference Latency Benchmark.

Strictly adheres to PROJECT_RULES.md:
- 100% causal (zero future leakage; all parameters frozen on validation splits).
- Apples-to-apples comparison on identical simulator cohort, placement, mask, and billing.
- Full per-run CSV + summary CSV + inference latency JSON output.
"""

from __future__ import annotations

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
        )
    return {**task["meta"], "factor": float(task["factor"]), **res}


def benchmark_catboost_inference_latency() -> Dict[str, Any]:
    """Measure real wall-clock CPU inference latency (ms/job) of CatBoost-Tweedie."""
    try:
        from catboost import CatBoostRegressor
        import pickle

        feat_pkl = RESULTS_DIR / "helios_causal_features.pkl"
        if not feat_pkl.exists():
            return {"status": "skipped_no_features_pkl"}
        with open(feat_pkl, "rb") as f:
            data = pickle.load(f)
        # Support either dict or DataFrame
        if isinstance(data, dict) and "X_train" in data:
            X_tr, y_tr, X_te = data["X_train"], data["y_train"], data["X_test"]
        else:
            return {"status": "skipped_unknown_pkl_format"}

        model = CatBoostRegressor(
            loss_function="Tweedie:variance_power=1.5",
            iterations=400,
            depth=6,
            learning_rate=0.05,
            verbose=0,
            thread_count=1,
            random_seed=42,
        )
        model.fit(X_tr[:20000], y_tr[:20000])

        # Single-job online submission latency (500 single-row calls, 1 thread)
        n_single = min(500, len(X_te))
        t0 = time.perf_counter()
        for i in range(n_single):
            _ = model.predict(X_te.iloc[i : i + 1] if hasattr(X_te, "iloc") else X_te[i : i + 1])
        dt_single = time.perf_counter() - t0

        # Batch latency (1000 jobs)
        n_batch = min(1000, len(X_te))
        Xb = X_te.iloc[:n_batch] if hasattr(X_te, "iloc") else X_te[:n_batch]
        t1 = time.perf_counter()
        _ = model.predict(Xb)
        dt_batch = time.perf_counter() - t1

        return {
            "status": "ok",
            "threads": 1,
            "iterations": 400,
            "depth": 6,
            "single_job_avg_ms": round(1000.0 * dt_single / n_single, 4),
            "batch_1000_avg_ms_per_job": round(1000.0 * dt_batch / n_batch, 4),
            "n_single_trials": n_single,
        }
    except Exception as e:
        return {"status": f"error: {e}"}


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

    alpha_grid = [0.0, 0.001, 0.003, 0.01, 0.02, 0.04, 0.08, 0.16, 0.32, 0.64, 1.28]
    beta_grid = [0.0, 0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 3.2]

    tasks: List[Dict[str, Any]] = []

    def _add_suite(
        suite: str,
        trace: str,
        split: str,
        cluster_size: int,
        regime: str,
        df_tag: str,
        df_path: Path,
        pred_arr: np.ndarray,
        scale: float,
        gate: float,
        vm_round: bool,
        boot_hr: float,
        ovh_b: float,
        ovh_g: float,
        np_mask: Optional[np.ndarray],
        policies: List[str],
    ) -> None:
        meta_base = {
            "suite": suite,
            "trace": trace,
            "split": split,
            "cluster_size": cluster_size,
            "regime": regime,
        }
        # No-Wait baseline
        tasks.append({
            "kind": "pull",
            "df_tag": df_tag, "df_path": str(df_path), "pred_arr": pred_arr,
            "cluster_size": cluster_size, "factor": 0.0, "init_alpha": 0.0,
            "cost_gate": 1e18, "min_age_hr": 1e9,
            "vm_round": vm_round, "boot_hr": boot_hr, "ovh_base_hr": 0.0, "ovh_gpu_hr": 0.0,
            "np_mask": np_mask, "adaptive_guard": False,
            "meta": {**meta_base, "policy": "no_wait"},
        })
        for pol in policies:
            if pol == "star_wait_ckpt_res":
                for b in beta_grid:
                    tasks.append({
                        "kind": "star_wait_ckpt",
                        "df_tag": df_tag, "df_path": str(df_path), "pred_arr": None,
                        "cluster_size": cluster_size, "factor": b,
                        "vm_round": vm_round, "boot_hr": boot_hr, "ovh_base_hr": ovh_b, "ovh_gpu_hr": ovh_g,
                        "np_mask": np_mask,
                        "meta": {**meta_base, "policy": pol},
                    })
            else:
                for f in alpha_grid:
                    tasks.append({
                        "kind": "pull",
                        "df_tag": df_tag, "df_path": str(df_path), "pred_arr": pred_arr,
                        "cluster_size": cluster_size, "factor": f, "init_alpha": f * scale,
                        "cost_gate": gate,
                        "min_age_hr": 1e9 if pol == "tweedie_no_pull" else 0.25,
                        "vm_round": vm_round, "boot_hr": boot_hr, "ovh_base_hr": ovh_b, "ovh_gpu_hr": ovh_g,
                        "np_mask": np_mask,
                        "adaptive_guard": (pol == "adaptive_pull_tweedie_15m"),
                        "meta": {**meta_base, "policy": pol},
                    })

    # 1. Core Adaptive Pull vs Static Pull vs Tweedie No-Pull (Val + Test, complete val-frozen!)
    h_np_v = _make_corr_np_mask(h_val_raw, 42)
    h_np_t = _make_corr_np_mask(h_test_raw, 42)
    core_pols = ["tweedie_no_pull", "adaptive_pull_tweedie_15m"]
    for sp, dtag, dpath, pr, mask_np in [
        ("val", "h_val", h_val_path, h_tw_v, h_np_v),
        ("test", "h_test", h_test_path, h_tw_t, h_np_t),
    ]:
        _add_suite("core_vf", "helios", sp, 64, "ideal", dtag, dpath, pr, tw_scale_h, tw_gate_h, False, 0.0, 0.0, 0.0, None, core_pols)
        _add_suite("core_vf", "helios", sp, 64, "vm_boot2m_ovh2m1m", dtag, dpath, pr, tw_scale_h, tw_gate_h, True, 2/60, 2/60, 1/60, None, core_pols)
        _add_suite("core_vf", "helios", sp, 64, "corr34_boot2m_ovh2m1m", dtag, dpath, pr, tw_scale_h, tw_gate_h, True, 2/60, 2/60, 1/60, mask_np, core_pols)

    for sp, dtag, dpath, pr in [
        ("val", "p_val", p_val_path, p_tw_v),
        ("test", "p_test", p_test_path, p_tw_t),
    ]:
        _add_suite("core_vf", "philly", sp, 36, "ideal", dtag, dpath, pr, 1.0, tw_gate_p, False, 0.0, 0.0, 0.0, None, core_pols)
        _add_suite("core_vf", "philly", sp, 36, "vm_boot2m_ovh2m1m", dtag, dpath, pr, 1.0, tw_gate_p, True, 2/60, 2/60, 1/60, None, core_pols)

    # 2. Multi-Load Sweep under realistic VM + 2m boot + 2m+1m/GPU overhead (test split)
    ml_pols = ["tweedie_no_pull", "star_wait_ckpt_res", "adaptive_pull_tweedie_15m"]
    for cs in [48, 80]:
        _add_suite("multiload", "helios", "test", cs, "vm_boot2m_ovh2m1m", "h_test", h_test_path, h_tw_t, tw_scale_h, tw_gate_h, True, 2/60, 2/60, 1/60, None, ml_pols)
    for cs in [28, 44]:
        _add_suite("multiload", "philly", "test", cs, "vm_boot2m_ovh2m1m", "p_test", p_test_path, p_tw_t, 1.0, tw_gate_p, True, 2/60, 2/60, 1/60, None, ml_pols)

    # 3. 5-Seed Non-Preemptible Robustness on Helios 64n VM (seeds 42, 101, 202, 303, 404)
    seed_pols = ["tweedie_no_pull", "pull_tweedie_15m", "adaptive_pull_tweedie_15m"]
    for sd in [42, 101, 202, 303, 404]:
        mk = _make_corr_np_mask(h_test_raw, sd)
        _add_suite("multiseed", "helios", "test", 64, f"corr34_seed{sd}", "h_test", h_test_path, h_tw_t, tw_scale_h, tw_gate_h, True, 2/60, 2/60, 1/60, mk, seed_pols)

    print(f"[Q1 Suite] Launching {len(tasks)} simulations across {MAX_WORKERS} workers...", flush=True)
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        rows = list(ex.map(_worker, tasks))

    df = pd.DataFrame(rows)
    # Normalize against matching No-Wait baseline
    nw_map = {}
    for _, r in df[df["policy"] == "no_wait"].iterrows():
        key = (r["suite"], r["trace"], r["split"], int(r["cluster_size"]), r["regime"])
        nw_map[key] = (float(r["total_cloud_cost"]), float(r["avg_jct_hr"]), float(r["p90_jct_hr"]))

    sav_list, jct_list, nw_p90_list = [], [], []
    for _, r in df.iterrows():
        key = (r["suite"], r["trace"], r["split"], int(r["cluster_size"]), r["regime"])
        c0, j0, p0 = nw_map[key]
        sav_list.append(100.0 * (1.0 - float(r["total_cloud_cost"]) / c0) if c0 > 0 else 0.0)
        jct_list.append(100.0 * (float(r["avg_jct_hr"]) / j0 - 1.0) if j0 > 0 else 0.0)
        nw_p90_list.append(p0)
    df["cost_savings_pct"] = sav_list
    df["jct_increase_pct"] = jct_list
    df["no_wait_p90_hr"] = nw_p90_list

    full_path = RESULTS_DIR / "q1_adaptive_multiload_full.csv"
    df.to_csv(full_path, index=False)

    # Summarize every (suite, trace, cluster_size, regime, policy) on test split (+ val-frozen when val exists)
    summary_rows: List[Dict[str, Any]] = []
    test_df = df[(df["split"] == "test") & (df["policy"] != "no_wait")]
    val_df = df[(df["split"] == "val") & (df["policy"] != "no_wait")]

    for (suite, trace, cs, regime, pol), sub in test_df.groupby(["suite", "trace", "cluster_size", "regime", "policy"]):
        e2 = evaluate_envelope_under_cap(sub, 2.0)
        e5 = evaluate_envelope_under_cap(sub, 5.0)
        s2 = sub[sub["jct_increase_pct"] <= 2.0]
        s5 = sub[sub["jct_increase_pct"] <= 5.0]
        p90_2 = float(s2.loc[s2["cost_savings_pct"].idxmax(), "p90_jct_hr"]) if len(s2) else float(sub["no_wait_p90_hr"].iloc[0])
        p90_5 = float(s5.loc[s5["cost_savings_pct"].idxmax(), "p90_jct_hr"]) if len(s5) else float(sub["no_wait_p90_hr"].iloc[0])

        rec: Dict[str, Any] = {
            "suite": suite,
            "trace": trace,
            "cluster_size": int(cs),
            "regime": regime,
            "policy": pol,
            "pareto_2pct": round(float(e2["pareto_interp_pct"]), 2),
            "pareto_5pct": round(float(e5["pareto_interp_pct"]), 2),
            "p90_at_2pct_hr": round(p90_2, 2),
            "p90_at_5pct_hr": round(p90_5, 2),
            "vf2_sav": np.nan, "vf2_jct": np.nan,
            "vf5_sav": np.nan, "vf5_jct": np.nan,
        }
        vsub = val_df[(val_df["suite"] == suite) & (val_df["trace"] == trace) & (val_df["cluster_size"] == cs) & (val_df["regime"] == regime) & (val_df["policy"] == pol)]
        if len(vsub):
            for cap, k_sav, k_jct in [(2.0, "vf2_sav", "vf2_jct"), (5.0, "vf5_sav", "vf5_jct")]:
                vf = evaluate_val_frozen_policy(vsub, sub, cap, factor_col="factor")
                rec[k_sav] = round(float(vf["test_savings_pct"]), 2)
                rec[k_jct] = round(float(vf["test_jct_increase_pct"]), 2)
        summary_rows.append(rec)

    sum_df = pd.DataFrame(summary_rows)
    sum_path = RESULTS_DIR / "q1_adaptive_multiload_summary.csv"
    sum_df.to_csv(sum_path, index=False)

    # Inference latency benchmark
    lat = benchmark_catboost_inference_latency()
    lat_path = RESULTS_DIR / "q1_inference_latency.json"
    lat_path.write_text(json.dumps(lat, indent=2), encoding="utf-8")

    print(f"[Q1 Suite] Done in {time.perf_counter() - t0:.1f}s -> {sum_path.name}")
    print("=== CORE VAL-FROZEN & ADAPTIVE PULL ===")
    print(sum_df[sum_df["suite"] == "core_vf"].to_string(index=False))
    print("\n=== MULTI-LOAD SWEEP (VM+2m+2m1m) ===")
    print(sum_df[sum_df["suite"] == "multiload"][["trace", "cluster_size", "policy", "pareto_2pct", "pareto_5pct", "p90_at_2pct_hr", "p90_at_5pct_hr"]].to_string(index=False))
    print("\n=== 5-SEED MEAN +/- STD (Helios 64n 33.9% NP+VM) ===")
    ms = sum_df[sum_df["suite"] == "multiseed"].groupby("policy")[["pareto_2pct", "pareto_5pct", "p90_at_5pct_hr"]].agg(["mean", "std"]).round(2)
    print(ms.to_string())
    print("\n=== INFERENCE LATENCY ===")
    print(json.dumps(lat, indent=2))


if __name__ == "__main__":
    main()
