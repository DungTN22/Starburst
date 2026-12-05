"""Module E: Deep Upgrade for Gap 1 (Two-Stage Hurdle Tail & Real Microbenchmark) and Gap 2 (Correlated Non-Preemptible & Shared Bandwidth Contention)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor
from scipy.stats import spearmanr

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.data_features import ALL_MODEL_FEATURES, CAT_FEATURES, get_split_training_masks  # noqa: E402
from core.eval_utils import evaluate_envelope_under_cap, evaluate_val_frozen_policy  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR, PROJECT_ROOT, RESULTS_DIR  # noqa: E402
from core.realism_sim import run_realistic_starburst_sim  # noqa: E402
from core.sim_runner import align_predictions_by_id, build_jobs_from_df, run_hybrid_star_sim  # noqa: E402
from core.train_predictors import compute_prediction_metrics  # noqa: E402
from experiments.run_experiments import BASE_ALPHA_GRID, STAR_GRID, WARMUP_JOBS  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def _sim_worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    res = _run_helper(jobs, task)
    st = res["summary_stats"]
    use_prof_bill = task.get("profile_mask") is not None
    cost_val = float(st.get("total_billed_with_prof_cost", st["total_cloud_cost"])) if use_prof_bill else float(st["total_cloud_cost"])
    jct_val = float(st.get("avg_real_jct", st["avg_jct"]))
    return {
        **task["meta"],
        "factor": float(task["factor"]),
        "total_cloud_cost": cost_val,
        "avg_jct_hr": jct_val,
        "p90_jct_hr": float(st["90_jct"]),
        "preempted_jobs": int(st["preempted_jobs"]),
        "mean_preempt_ovh_min": float(st.get("mean_preempt_ovh_min", 0.0)),
    }


def _run_helper(jobs, task):
    if task.get("profile_mask") is not None:
        return run_hybrid_star_sim(
            jobs=jobs,
            cluster_size=int(task.get("cluster_size", 64)),
            beta=0.0,
            init_alpha=float(task["init_alpha"]),
            preempt_cloud_ratio=-1.0,
            long_job_thres=-1.0,
            cost_gate_threshold=float(task.get("cost_gate", 0.0)),
            include_first_cloud_seg_on_retimeout=True,
            profile_mask=task["profile_mask"],
            profile_overhead_hr=float(task["profile_ovh_hr"]),
            symmetric_warmup_cohort=True,
            warmup_jobs=WARMUP_JOBS,
        )
    return run_realistic_starburst_sim(
        jobs=jobs,
        cluster_size=int(task.get("cluster_size", 64)),
        beta=float(task["beta"]),
        init_alpha=float(task["init_alpha"]),
        preempt_cloud_ratio=float(task["preempt_cloud_ratio"]),
        long_job_thres=float(task["long_job_thres"]),
        preempt_overhead_hr=float(task.get("preempt_ovh_hr", 0.0)),
        preempt_overhead_per_gpu_hr=float(task.get("preempt_ovh_per_gpu_hr", 0.0)),
        cost_gate_threshold=float(task.get("cost_gate", 0.0)),
        non_preemptible_mask=task.get("non_preemptible_mask"),
        include_first_cloud_seg_on_retimeout=True,
        preempt_bw_gbps=float(task.get("preempt_bw_gbps", 0.0)),
        ckpt_gb_per_gpu=float(task.get("ckpt_gb_per_gpu", 0.0)),
        preempt_ctrl_hr=float(task.get("preempt_ctrl_hr", 0.0)),
        symmetric_warmup_cohort=True,
        warmup_jobs=WARMUP_JOBS,
    )


def _run_hardware_microbenchmark() -> Dict[str, Any]:
    """Measure local NVMe/SSD checkpoint write+fsync, OS-buffered sequential read (MiB/s) & compute step CV."""
    bench: Dict[str, Any] = {"write_fsync": [], "step_timing": {}, "units": "MiB/s (1 MiB = 1048576 B)", "read_note": "OS-buffered sequential read"}
    rng = np.random.default_rng(2026)
    with tempfile.TemporaryDirectory() as tmpd:
        for size_mb in (32, 128, 256):
            n_floats = (size_mb * 1024 * 1024) // 4
            buf = rng.standard_normal(n_floats, dtype=np.float32).tobytes()
            fpath = Path(tmpd) / f"ckpt_{size_mb}mib.bin"

            t0 = time.perf_counter()
            with open(fpath, "wb") as f:
                f.write(buf)
                f.flush()
                os.fsync(f.fileno())
            t_write = time.perf_counter() - t0

            t1 = time.perf_counter()
            with open(fpath, "rb") as f:
                _ = f.read()
            t_read = time.perf_counter() - t1

            fpath.unlink(missing_ok=True)
            bench["write_fsync"].append(
                {
                    "size_mib": int(size_mb),
                    "write_fsync_sec": float(t_write),
                    "write_mib_per_s": float(size_mb / max(t_write, 1e-6)),
                    "read_sec": float(t_read),
                    "read_mib_per_s": float(size_mb / max(t_read, 1e-6)),
                }
            )

    # Matrix multiplication step timing across 60 iterations (1024x1024 fp32)
    a = rng.standard_normal((1024, 1024), dtype=np.float32)
    b = rng.standard_normal((1024, 1024), dtype=np.float32)
    _ = a @ b  # warmup
    step_ms: List[float] = []
    for _ in range(60):
        ts = time.perf_counter()
        c = a @ b
        _ = float(c[0, 0])
        step_ms.append(1000.0 * (time.perf_counter() - ts))
    arr_ms = np.asarray(step_ms, dtype=np.float64)
    bench["step_timing"] = {
        "iters": 60,
        "matrix_dim": "1024x1024_fp32",
        "mean_ms": float(np.mean(arr_ms)),
        "std_ms": float(np.std(arr_ms)),
        "cv": float(np.std(arr_ms) / max(np.mean(arr_ms), 1e-9)),
        "p95_p50_ratio": float(np.percentile(arr_ms, 95) / max(np.percentile(arr_ms, 50), 1e-9)),
    }
    w_speeds = [x["write_mib_per_s"] for x in bench["write_fsync"]]
    r_speeds = [x["read_mib_per_s"] for x in bench["write_fsync"]]
    bench["mean_write_mb_s"] = float(np.mean(w_speeds))
    bench["mean_read_mb_s"] = float(np.mean(r_speeds))
    return bench


def _add_tail_features(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """Derive 4 extra strictly causal upper-tail interaction features from existing causal cols."""
    out = df.copy()
    out["user_tail_skew"] = np.log1p(np.maximum(0.0, out["user_p90_sec"] / np.maximum(out["user_median_sec"], 1.0)))
    out["user_gpu_hr_proxy"] = out["log1p_gpu"] * out["user_log_mean"]
    out["user_long_weight"] = out["user_long1h_rate"] * (1.0 + out["user_log_std"])
    out["is_multigpu"] = (out["gpu_num"] > 1).astype(np.float64)
    extra = ["user_tail_skew", "user_gpu_hr_proxy", "user_long_weight", "is_multigpu"]
    return out, list(ALL_MODEL_FEATURES) + extra


def _train_two_stage_hurdle(
    df_all: pd.DataFrame,
    val_tr_mask: np.ndarray,
    test_tr_mask: np.ndarray,
    val_mask: np.ndarray,
    test_mask: np.ndarray,
    feat_cols: List[str],
    vp_grid=(1.25, 1.5, 1.8),
) -> Tuple[Dict[str, np.ndarray], Dict[str, np.ndarray]]:
    """Train Two-Stage Hurdle + Conditional Upper-Tail Tweedie (zero validation leakage via internal 80/20 train sub-split)."""
    df_val_tr = df_all.loc[val_tr_mask]
    df_val = df_all.loc[val_mask]
    df_test_tr = df_all.loc[test_tr_mask]
    df_test = df_all.loc[test_mask]

    # Chronological internal 80/20 sub-split of df_val_tr for early stopping & power calibration (validation stays strictly out-of-sample)
    n_vtr = len(df_val_tr)
    cut_cal = int(0.80 * n_vtr)
    df_sub_tr = df_val_tr.iloc[:cut_cal]
    df_sub_cal = df_val_tr.iloc[cut_cal:]

    x_sub_tr, x_sub_cal = df_sub_tr[feat_cols], df_sub_cal[feat_cols]
    x_vtr, x_val = df_val_tr[feat_cols], df_val[feat_cols]
    x_ttr, x_test = df_test_tr[feat_cols], df_test[feat_cols]
    y_sub_tr = np.clip(df_sub_tr["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)
    y_sub_cal = np.clip(df_sub_cal["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)
    y_vtr = np.clip(df_val_tr["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)
    y_ttr = np.clip(df_test_tr["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)

    val_out: Dict[str, np.ndarray] = {}
    test_out: Dict[str, np.ndarray] = {}

    # Stage 1: Probability of heavy-tail job (duration >= 1h)
    y_sub_tr_bin = (y_sub_tr >= 1.0).astype(int)
    y_sub_cal_bin = (y_sub_cal >= 1.0).astype(int)
    y_vtr_bin = (y_vtr >= 1.0).astype(int)
    y_ttr_bin = (y_ttr >= 1.0).astype(int)

    clf_cal = CatBoostClassifier(
        iterations=900, learning_rate=0.05, depth=6, l2_leaf_reg=5.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    clf_cal.fit(x_sub_tr, y_sub_tr_bin, cat_features=CAT_FEATURES, eval_set=(x_sub_cal, y_sub_cal_bin), early_stopping_rounds=60, verbose=False)
    clf_iters = max(80, int(clf_cal.get_best_iteration()) + 1)

    clf_val = CatBoostClassifier(
        iterations=clf_iters, learning_rate=0.05, depth=6, l2_leaf_reg=5.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    clf_val.fit(x_vtr, y_vtr_bin, cat_features=CAT_FEATURES, verbose=False)
    p_long_val = clf_val.predict_proba(x_val)[:, 1]

    clf_test = CatBoostClassifier(
        iterations=clf_iters, learning_rate=0.05, depth=6, l2_leaf_reg=5.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    clf_test.fit(x_ttr, y_ttr_bin, cat_features=CAT_FEATURES, verbose=False)
    p_long_test = clf_test.predict_proba(x_test)[:, 1]

    # Stage 2a: Short-regime Tweedie (all jobs) & Stage 2b: Conditional Long-Tail Regressor (rt >= 0.5h)
    long_sub_tr_mask = y_sub_tr >= 0.5
    long_vtr_mask = y_vtr >= 0.5
    long_ttr_mask = y_ttr >= 0.5

    reg_short_cal = CatBoostRegressor(
        loss_function="Tweedie:variance_power=1.5", iterations=1000, learning_rate=0.05, depth=7, l2_leaf_reg=5.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    reg_short_cal.fit(x_sub_tr, y_sub_tr, cat_features=CAT_FEATURES, eval_set=(x_sub_cal, y_sub_cal), early_stopping_rounds=60, verbose=False)
    iters_base = max(80, int(reg_short_cal.get_best_iteration()) + 1)

    reg_short_val = CatBoostRegressor(
        loss_function="Tweedie:variance_power=1.5", iterations=iters_base, learning_rate=0.05, depth=7, l2_leaf_reg=5.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    reg_short_val.fit(x_vtr, y_vtr, cat_features=CAT_FEATURES, verbose=False)
    pred_base_val = np.clip(reg_short_val.predict(x_val), 1.0 / 3600.0, None)

    reg_short_test = CatBoostRegressor(
        loss_function="Tweedie:variance_power=1.5", iterations=iters_base, learning_rate=0.05, depth=7, l2_leaf_reg=5.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    reg_short_test.fit(x_ttr, y_ttr, cat_features=CAT_FEATURES, verbose=False)
    pred_base_test = np.clip(reg_short_test.predict(x_test), 1.0 / 3600.0, None)

    reg_long_cal = CatBoostRegressor(
        loss_function="Tweedie:variance_power=1.25", iterations=800, learning_rate=0.05, depth=7, l2_leaf_reg=3.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    reg_long_cal.fit(x_sub_tr[long_sub_tr_mask], y_sub_tr[long_sub_tr_mask], cat_features=CAT_FEATURES, verbose=False)

    # Calibrate power-1.35 scale strictly on internal pre-validation calibration block df_sub_cal
    p_long_cal = clf_cal.predict_proba(x_sub_cal)[:, 1]
    pred_base_cal = np.clip(reg_short_cal.predict(x_sub_cal), 1.0 / 3600.0, None)
    pred_tail_cal = np.clip(reg_long_cal.predict(x_sub_cal), 0.5, None)
    hurdle_cal = (1.0 - p_long_cal) * pred_base_cal + p_long_cal * np.maximum(pred_base_cal, pred_tail_cal)
    pwr_cal = np.power(np.clip(hurdle_cal, 1.0 / 3600.0, None), 1.35)
    scale = float(np.mean(y_sub_cal) / max(np.mean(pwr_cal), 1e-9))

    reg_long_val = CatBoostRegressor(
        loss_function="Tweedie:variance_power=1.25", iterations=800, learning_rate=0.05, depth=7, l2_leaf_reg=3.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    reg_long_val.fit(x_vtr[long_vtr_mask], y_vtr[long_vtr_mask], cat_features=CAT_FEATURES, verbose=False)
    pred_tail_val = np.clip(reg_long_val.predict(x_val), 0.5, None)

    reg_long_test = CatBoostRegressor(
        loss_function="Tweedie:variance_power=1.25", iterations=800, learning_rate=0.05, depth=7, l2_leaf_reg=3.0, random_seed=42, allow_writing_files=False, verbose=False
    )
    reg_long_test.fit(x_ttr[long_ttr_mask], y_ttr[long_ttr_mask], cat_features=CAT_FEATURES, verbose=False)
    pred_tail_test = np.clip(reg_long_test.predict(x_test), 0.5, None)

    hurdle_val = (1.0 - p_long_val) * pred_base_val + p_long_val * np.maximum(pred_base_val, pred_tail_val)
    hurdle_test = (1.0 - p_long_test) * pred_base_test + p_long_test * np.maximum(pred_base_test, pred_tail_test)
    val_out["twostage_hurdle"] = hurdle_val
    test_out["twostage_hurdle"] = hurdle_test

    val_out["hurdle_power135"] = np.clip(np.power(np.clip(hurdle_val, 1.0 / 3600.0, None), 1.35) * scale, 1.0 / 3600.0, None)
    test_out["hurdle_power135"] = np.clip(np.power(np.clip(hurdle_test, 1.0 / 3600.0, None), 1.35) * scale, 1.0 / 3600.0, None)
    return val_out, test_out


def main() -> None:
    t0 = time.perf_counter()
    print("[Module E1b] Running real hardware microbenchmark...")
    bench = _run_hardware_microbenchmark()
    (RESULTS_DIR / "e1_local_microbench.json").write_text(json.dumps(bench, indent=2), encoding="utf-8")
    measured_cv = float(bench["step_timing"]["cv"])
    print(f"[Module E1b] Measured write+fsync={bench['mean_write_mb_s']:.1f} MB/s, read={bench['mean_read_mb_s']:.1f} MB/s, step_CV={measured_cv:.3f}")

    # Load Helios & Philly raw/causal splits
    h_df_feat = pd.read_pickle(RESULTS_DIR / "helios_causal_features.pkl")
    h_val_raw = pd.read_csv(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_raw = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    h_val_pred = pd.read_csv(RESULTS_DIR / "val_predictions.csv")
    h_test_pred = pd.read_csv(RESULTS_DIR / "test_predictions.csv")

    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale_h = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    tw_ir_h = float(g2_proto["best_selective_cfg"]["tweedie"]["init_ratio"])
    tw_gate_h = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])

    # --- E1a: Two-Stage Hurdle Predictor on Helios 64n ---
    print("[Module E1a] Training Two-Stage Hurdle Upper-Tail predictors...")
    h_ext, feat_ext = _add_tail_features(h_df_feat)
    ds_meta = sel_proto["dataset_meta"]
    val_tr_m, test_tr_m = get_split_training_masks(h_ext, pd.Timestamp(ds_meta["cut_val"]), pd.Timestamp(ds_meta["cut_test"]))
    val_m = (h_ext["split"] == "validation").to_numpy()
    test_m = (h_ext["split"] == "test").to_numpy()

    hurdle_v, hurdle_t = _train_two_stage_hurdle(h_ext, val_tr_m, test_tr_m, val_m, test_m, feat_ext)
    # Align hurdle predictions cleanly to cluster_log order via job_id
    hv_df = pd.DataFrame({"job_id": h_ext.loc[val_m, "job_id"].values, "pred_hurdle": hurdle_v["twostage_hurdle"], "pred_hurdle_pwr": hurdle_v["hurdle_power135"]})
    ht_df = pd.DataFrame({"job_id": h_ext.loc[test_m, "job_id"].values, "pred_hurdle": hurdle_t["twostage_hurdle"], "pred_hurdle_pwr": hurdle_t["hurdle_power135"]})

    pred_rows = []
    for pname, col, df_src in [
        ("catboost_log", "pred_catboost_log_hr", h_test_pred),
        ("catboost_tweedie", "pred_catboost_tweedie_hr", h_test_pred),
        ("twostage_hurdle", "pred_hurdle", ht_df),
        ("hurdle_power135", "pred_hurdle_pwr", ht_df),
    ]:
        arr = align_predictions_by_id(h_test_raw, df_src, col)
        tmp = pd.DataFrame(
            {
                "runtime_hr": h_test_raw["duration"].to_numpy(dtype=np.float64) / 3600.0,
                "resource_weight": (h_test_raw["gpu_num"] + h_test_raw["cpu_num"] / 53.0).to_numpy(dtype=np.float64),
                "true_cost": ((h_test_raw["gpu_num"] + h_test_raw["cpu_num"] / 53.0) * h_test_raw["duration"] / 3600.0).to_numpy(dtype=np.float64),
            }
        )
        met = compute_prediction_metrics(tmp, arr, "test", pname)
        pred_rows.append({"trace": "helios", **met})

    # Simulate Pareto performance of hurdle predictors on Helios 64n
    h_val_path = str(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_path = str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    tw_val_arr = align_predictions_by_id(h_val_raw, h_val_pred, "pred_catboost_tweedie_hr")
    tw_test_arr = align_predictions_by_id(h_test_raw, h_test_pred, "pred_catboost_tweedie_hr")
    hu_val_arr = align_predictions_by_id(h_val_raw, hv_df, "pred_hurdle")
    hu_test_arr = align_predictions_by_id(h_test_raw, ht_df, "pred_hurdle")
    hp_val_arr = align_predictions_by_id(h_val_raw, hv_df, "pred_hurdle_pwr")
    hp_test_arr = align_predictions_by_id(h_test_raw, ht_df, "pred_hurdle_pwr")

    tasks_e1: List[Dict[str, Any]] = []
    for sp, tag, path, a_tw, a_hu, a_hp in [
        ("val", "h_val", h_val_path, tw_val_arr, hu_val_arr, hp_val_arr),
        ("test", "h_test", h_test_path, tw_test_arr, hu_test_arr, hp_test_arr),
    ]:
        tasks_e1.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "factor": 0.0, "pred_arr": None, "meta": {"group": "e1a", "split": sp, "policy": "no_wait"}})
        for pname, parr, sc in [("catboost_tweedie", a_tw, tw_scale_h), ("twostage_hurdle", a_hu, 1.0), ("hurdle_power135", a_hp, 1.0)]:
            for a in BASE_ALPHA_GRID:
                tasks_e1.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": float(a * sc), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "factor": float(a * sc), "pred_arr": parr, "meta": {"group": "e1a", "split": sp, "policy": pname}})

    # --- E1b: Non-Gaussian Heavy-Tail Probe Stress on Module A (Helios 64n Top-10% VIP gate) ---
    rng = np.random.default_rng(2026)
    val_est_cost = (h_val_raw["gpu_num"] + h_val_raw["cpu_num"] / 53.0).to_numpy() * tw_val_arr
    test_est_cost = (h_test_raw["gpu_num"] + h_test_raw["cpu_num"] / 53.0).to_numpy() * tw_test_arr
    tau_vip = float(np.percentile(val_est_cost, 90))
    pmask_val = val_est_cost >= tau_vip
    pmask_test = test_est_cost >= tau_vip

    rt_val = h_val_raw["duration"].to_numpy(dtype=np.float64) / 3600.0
    rt_test = h_test_raw["duration"].to_numpy(dtype=np.float64) / 3600.0

    # Baseline Gaussian 0.13 vs Correlated/Heavy-tail Student-t noise (df=3) + 15% probe-fail fallback to Tweedie
    t_val_noise = np.exp(rng.standard_t(df=3, size=len(rt_val)) * max(0.13, measured_cv) * 1.5).clip(0.35, 3.0)
    t_test_noise = np.exp(rng.standard_t(df=3, size=len(rt_test)) * max(0.13, measured_cv) * 1.5).clip(0.35, 3.0)
    fail_val = rng.random(len(rt_val)) < 0.15
    fail_test = rng.random(len(rt_test)) < 0.15

    vip_ht_val = np.where(pmask_val, np.where(fail_val, tw_val_arr, rt_val * t_val_noise), tw_val_arr)
    vip_ht_test = np.where(pmask_test, np.where(fail_test, tw_test_arr, rt_test * t_test_noise), tw_test_arr)
    vip_g_val = np.where(pmask_val, rt_val * np.exp(rng.normal(0.0, 0.13, size=len(rt_val))).clip(0.5, 2.0), tw_val_arr)
    vip_g_test = np.where(pmask_test, rt_test * np.exp(rng.normal(0.0, 0.13, size=len(rt_test))).clip(0.5, 2.0), tw_test_arr)

    for sp, tag, path, pg, ph, pm in [("val", "h_val", h_val_path, vip_g_val, vip_ht_val, pmask_val), ("test", "h_test", h_test_path, vip_g_test, vip_ht_test, pmask_test)]:
        for pname, parr in [("vip10_gauss_1m", pg), ("vip10_heavytail_fail15_2m", ph)]:
            ovh_hr = (1.0 / 60.0) if "gauss" in pname else (2.0 / 60.0)
            for a in BASE_ALPHA_GRID:
                tasks_e1.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": float(a), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "profile_mask": pm, "profile_ovh_hr": ovh_hr, "factor": float(a), "pred_arr": parr, "meta": {"group": "e1b_prof", "split": sp, "policy": pname}})

    # --- E2: Correlated Non-Preemptible + Shared Bandwidth Contention (Helios 64n) ---
    # Generate correlated masks on test/val:
    # (1) random 50%; (2) multi-GPU/multi-node correlated (gpu >= 4 or node > 1 or 45% of gpu==2);
    # (3) user-framework correlated (half of users deterministic crc32 hash -> non-preemptible)
    rng_m = np.random.default_rng(42)
    rand50_v = rng_m.random(len(h_val_raw)) < 0.50
    rand50_t = rng_m.random(len(h_test_raw)) < 0.50
    gpu_t = h_test_raw["gpu_num"].to_numpy()
    gpu_v = h_val_raw["gpu_num"].to_numpy()
    node_t = h_test_raw["node_num"].to_numpy()
    node_v = h_val_raw["node_num"].to_numpy()
    corr_multigpu_v = (gpu_v >= 4) | (node_v > 1) | ((gpu_v == 2) & (rng_m.random(len(gpu_v)) < 0.45))
    corr_multigpu_t = (gpu_t >= 4) | (node_t > 1) | ((gpu_t == 2) & (rng_m.random(len(gpu_t)) < 0.45))
    usr_corr_v = h_val_raw["user"].astype(str).apply(lambda u: (zlib.crc32(u.encode("utf-8")) % 2) == 0).to_numpy()
    usr_corr_t = h_test_raw["user"].astype(str).apply(lambda u: (zlib.crc32(u.encode("utf-8")) % 2) == 0).to_numpy()

    tasks_e2: List[Dict[str, Any]] = []
    # 2 GB per GPU checkpoint across shared link bw in {inf, 40, 25, 10} Gbps
    regimes_e2 = [
        ("rand50_bw_inf", "rand50", 0.0, 0.0),
        ("corr_multigpu_bw_inf", "corr_multigpu", 0.0, 0.0),
        ("corr_user_bw_inf", "corr_user", 0.0, 0.0),
        ("corr_multigpu_bw40g", "corr_multigpu", 40.0, 2.0),
        ("corr_multigpu_bw25g", "corr_multigpu", 25.0, 2.0),
        ("corr_multigpu_bw10g", "corr_multigpu", 10.0, 2.0),
    ]
    mask_map_v = {"rand50": rand50_v, "corr_multigpu": corr_multigpu_v, "corr_user": usr_corr_v}
    mask_map_t = {"rand50": rand50_t, "corr_multigpu": corr_multigpu_t, "corr_user": usr_corr_t}

    for sp, tag, path, a_tw, mmap, rlist in [
        ("val", "h_val", h_val_path, tw_val_arr, mask_map_v, [regimes_e2[0]]),
        ("test", "h_test", h_test_path, tw_test_arr, mask_map_t, regimes_e2),
    ]:
        for rname, mkey, bw_gbps, ckpt_g in rlist:
            np_mask = mmap[mkey]
            mbase = {"group": "e2", "split": sp, "regime": rname, "bw_gbps": bw_gbps, "nonpreempt_pct": float(100.0 * np.mean(np_mask))}
            for b in STAR_GRID:
                tasks_e2.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": 0.0, "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": 0.0, "non_preemptible_mask": np_mask, "preempt_bw_gbps": bw_gbps, "ckpt_gb_per_gpu": ckpt_g, "preempt_ctrl_hr": 1.0 / 60.0, "factor": float(b), "pred_arr": None, "meta": {**mbase, "policy": "star_wait"}})
                tasks_e2.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": tw_ir_h * float(b), "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": tw_gate_h, "non_preemptible_mask": np_mask, "preempt_bw_gbps": bw_gbps, "ckpt_gb_per_gpu": ckpt_g, "preempt_ctrl_hr": 1.0 / 60.0, "factor": float(b), "pred_arr": a_tw, "meta": {**mbase, "policy": "selective_hybrid_tweedie"}})

    all_tasks = tasks_e1 + tasks_e2
    print(f"[Module E] Running {len(all_tasks)} simulations across {MAX_WORKERS} workers...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        res_df = pd.DataFrame(list(pool.map(_sim_worker, all_tasks)))

    # Normalize metrics vs Helios 64n No-Wait per split
    for sp in ("val", "test"):
        nw = res_df[(res_df["group"] == "e1a") & (res_df["split"] == sp) & (res_df["policy"] == "no_wait")].iloc[0]
        m = res_df["split"] == sp
        res_df.loc[m, "cost_savings_pct"] = 100.0 * (float(nw["total_cloud_cost"]) - res_df.loc[m, "total_cloud_cost"]) / float(nw["total_cloud_cost"])
        res_df.loc[m, "jct_increase_pct"] = 100.0 * (res_df.loc[m, "avg_jct_hr"] - float(nw["avg_jct_hr"])) / float(nw["avg_jct_hr"])

    # Summarize E1a Tail Predictors + Pareto
    e1_val = res_df[(res_df["group"] == "e1a") & (res_df["split"] == "val") & (res_df["policy"] != "no_wait")]
    e1_test = res_df[(res_df["group"] == "e1a") & (res_df["split"] == "test") & (res_df["policy"] != "no_wait")]
    e1_rows = []
    for r in pred_rows:
        p = r["predictor"]
        e1_row = dict(r)
        sub_t = e1_test[e1_test["policy"] == p]
        sub_v = e1_val[e1_val["policy"] == p]
        if not sub_t.empty:
            ev2 = evaluate_envelope_under_cap(sub_t, 2.0)
            ev5 = evaluate_envelope_under_cap(sub_t, 5.0)
            vf2 = evaluate_val_frozen_policy(sub_v, sub_t, 2.0)
            vf5 = evaluate_val_frozen_policy(sub_v, sub_t, 5.0)
            e1_row.update(pareto_2pct=ev2["pareto_interp_pct"], pareto_5pct=ev5["pareto_interp_pct"], valfrozen_2pct=vf2["test_valfrozen_sav_pct"], valfrozen_5pct=vf5["test_valfrozen_sav_pct"])
        e1_rows.append(e1_row)
    pd.DataFrame(e1_rows).to_csv(RESULTS_DIR / "e1_tail_predictor_summary.csv", index=False)

    # Summarize E1b Profiling Stress
    p_val = res_df[(res_df["group"] == "e1b_prof") & (res_df["split"] == "val")]
    p_test = res_df[(res_df["group"] == "e1b_prof") & (res_df["split"] == "test")]
    p_rows = []
    for pname, sub_t in p_test.groupby("policy"):
        sub_v = p_val[p_val["policy"] == pname]
        ev2 = evaluate_envelope_under_cap(sub_t, 2.0)
        ev5 = evaluate_envelope_under_cap(sub_t, 5.0)
        vf2 = evaluate_val_frozen_policy(sub_v, sub_t, 2.0)
        vf5 = evaluate_val_frozen_policy(sub_v, sub_t, 5.0)
        p_rows.append({"policy": pname, "pareto_2pct": ev2["pareto_interp_pct"], "pareto_5pct": ev5["pareto_interp_pct"], "valfrozen_2pct": vf2["test_valfrozen_sav_pct"], "valfrozen_5pct": vf5["test_valfrozen_sav_pct"]})
    pd.DataFrame(p_rows).to_csv(RESULTS_DIR / "e1_profiling_stress.csv", index=False)

    # Summarize E2 Correlated & Bandwidth Contention
    e2_val = res_df[(res_df["group"] == "e2") & (res_df["split"] == "val")]
    e2_test = res_df[(res_df["group"] == "e2") & (res_df["split"] == "test")]
    e2_rows = []
    for (rname, pname), sub_t in e2_test.groupby(["regime", "policy"], as_index=False):
        sub_v = e2_val[e2_val["policy"] == pname]
        ev2 = evaluate_envelope_under_cap(sub_t, 2.0)
        ev5 = evaluate_envelope_under_cap(sub_t, 5.0)
        vf2 = evaluate_val_frozen_policy(sub_v, sub_t, 2.0)
        vf5 = evaluate_val_frozen_policy(sub_v, sub_t, 5.0)
        e2_rows.append(
            {
                "regime": rname,
                "policy": pname,
                "bw_gbps": float(sub_t["bw_gbps"].iloc[0]),
                "nonpreempt_pct": float(sub_t["nonpreempt_pct"].iloc[0]),
                "pareto_2pct": ev2["pareto_interp_pct"],
                "pareto_5pct": ev5["pareto_interp_pct"],
                "valfrozen_2pct": vf2["test_valfrozen_sav_pct"],
                "valfrozen_5pct": vf5["test_valfrozen_sav_pct"],
                "mean_preempt_ovh_min": float(sub_t["mean_preempt_ovh_min"].mean()),
            }
        )
    pd.DataFrame(e2_rows).to_csv(RESULTS_DIR / "e2_correlated_and_contention.csv", index=False)
    print(f"[Module E DONE] Elapsed {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
