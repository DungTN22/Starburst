"""Deep Gap 1 verification: heavy-tail compression mechanism, heteroscedastic lognormal, and causal power-law rescue."""

from __future__ import annotations

import concurrent.futures
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.data_features import ALL_MODEL_FEATURES, CAT_FEATURES, get_split_training_masks  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR as SPLITS_DIR, PROJECT_ROOT as ROOT, RESULTS_DIR  # noqa: E402
from core.sim_runner import build_jobs_from_df, run_native_sim  # noqa: E402
from core.train_predictors import compute_prediction_metrics  # noqa: E402
from experiments.run_experiments import BASE_ALPHA_GRID, WARMUP_JOBS, _monotone_pareto_interp  # noqa: E402

GAMMA_GRID = [1.0, 1.3, 1.6, 2.0]
POWER_BASES = ["catboost_log", "catboost_tweedie", "hist_median", "hist_mean"]


def _row_from_stats(
    split_name: str,
    policy_label: str,
    factor: float,
    st: Dict[str, Any],
    pred_col: str = "",
    cluster_size: int = 64,
) -> Dict[str, Any]:
    return {
        "split": split_name,
        "policy": policy_label,
        "cluster_size": int(cluster_size),
        "waiting_policy_name": "pred_linear_cost",
        "waiting_factor": float(factor),
        "init_ratio": 0.0,
        "preempt_cloud_ratio": -1.0,
        "long_job_thres": -1.0,
        "pred_col": pred_col,
        "total_cloud_cost": float(st["total_cloud_cost"]),
        "avg_cloud_cost": float(st["avg_cloud_cost"]),
        "avg_jct_hr": float(st["avg_jct"]),
        "avg_waiting_hr": float(st["avg_waiting"]),
        "p90_jct_hr": float(st["90_jct"]),
        "p99_jct_hr": float(st["99_jct"]),
        "p90_wait_hr": float(st["90_wait"]),
        "p99_wait_hr": float(st["99_wait"]),
        "cluster_utilization": float(st["cluster_utilization"]),
        "system_utilization": float(st["system_utilization"]),
        "scored_jobs": int(st["scored_jobs"]),
        "cloud_jobs": int(st["cloud_jobs"]),
        "cloud_job_fraction": float(st["cloud_job_fraction"]),
        "wasted_wait_hr": float(st["wasted_wait_hr"]),
        "total_wait_hr": float(st["total_wait_hr"]),
        "preempted_jobs": int(st["preempted_jobs"]),
    }


def _native_worker(task: Tuple[str, str, float, pd.DataFrame, np.ndarray, int, str]) -> Dict[str, Any]:
    split_name, policy_label, alpha, df_raw, pred_hr, cluster_size, pred_col = task
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=pred_hr)
    res = run_native_sim(
        jobs,
        cluster_size=cluster_size,
        waiting_policy_name="pred_linear_cost",
        waiting_factor=float(alpha),
        preempt_cloud_ratio=-1.0,
        long_job_thres=-1.0,
        warmup_jobs=WARMUP_JOBS,
        quiet=True,
    )
    return _row_from_stats(
        split_name,
        policy_label,
        float(alpha),
        res["summary_stats"],
        pred_col=pred_col,
        cluster_size=cluster_size,
    )


def _add_rel_metrics(df_rows: pd.DataFrame, no_wait_cost: float, no_wait_jct_hr: float) -> pd.DataFrame:
    out = df_rows.copy()
    out["cost_savings_pct"] = 100.0 * (no_wait_cost - out["total_cloud_cost"]) / no_wait_cost
    out["jct_increase_pct"] = 100.0 * (out["avg_jct_hr"] - no_wait_jct_hr) / no_wait_jct_hr
    return out


def _fit_catboost_ln_unc(
    df_feat: pd.DataFrame,
    val_job_ids: np.ndarray,
    test_job_ids: np.ndarray,
    cut_val: pd.Timestamp,
    cut_test: pd.Timestamp,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    val_tr_mask, test_tr_mask = get_split_training_masks(df_feat, cut_val, cut_test)
    val_eval_mask = df_feat["split"] == "validation"
    test_eval_mask = df_feat["split"] == "test"

    X_all = df_feat[ALL_MODEL_FEATURES].copy()
    for c in CAT_FEATURES:
        X_all[c] = X_all[c].astype(str)
    y_log_all = np.log(df_feat["duration_sec"].to_numpy(dtype=np.float64))

    X_tr = X_all.loc[val_tr_mask]
    y_tr = y_log_all[val_tr_mask]
    X_val = X_all.loc[val_eval_mask]
    y_val = y_log_all[val_eval_mask]

    best_cfg: Dict[str, Any] = {}
    best_val_rmse = float("inf")
    for depth in (6, 8):
        for l2 in (3.0, 10.0):
            model = CatBoostRegressor(
                loss_function="RMSEWithUncertainty",
                iterations=1200,
                learning_rate=0.06,
                depth=depth,
                l2_leaf_reg=l2,
                random_seed=42,
                allow_writing_files=False,
                verbose=0,
            )
            model.fit(
                X_tr,
                y_tr,
                cat_features=CAT_FEATURES,
                eval_set=(X_val, y_val),
                early_stopping_rounds=80,
                verbose=False,
            )
            preds_val = model.predict(X_val)
            assert preds_val.ndim == 2 and preds_val.shape[1] == 2, f"Unexpected shape {preds_val.shape}"
            mu_val = preds_val[:, 0]
            rmse = float(np.sqrt(np.mean((mu_val - y_val) ** 2)))
            best_iter = max(100, int(model.get_best_iteration() or 600))
            if rmse < best_val_rmse:
                best_val_rmse = rmse
                best_cfg = {"depth": depth, "l2_leaf_reg": l2, "iterations": best_iter, "val_log_rmse": rmse}

    # Refit on strict val_tr_mask for validation predictions (zero leakage)
    m_val = CatBoostRegressor(
        loss_function="RMSEWithUncertainty",
        iterations=best_cfg["iterations"],
        learning_rate=0.06,
        depth=best_cfg["depth"],
        l2_leaf_reg=best_cfg["l2_leaf_reg"],
        random_seed=42,
        allow_writing_files=False,
        verbose=0,
    )
    m_val.fit(X_tr, y_tr, cat_features=CAT_FEATURES, verbose=False)
    pv = m_val.predict(X_val)
    var_val = np.clip(pv[:, 1], 0.0, 4.0)
    pred_val_sec = np.clip(np.exp(pv[:, 0] + 0.5 * var_val), 1.0, 3600.0 * 240.0)
    assert not np.isnan(pred_val_sec).any()

    # Refit on strict test_tr_mask for test predictions
    X_tr_test = X_all.loc[test_tr_mask]
    y_tr_test = y_log_all[test_tr_mask]
    m_test = CatBoostRegressor(
        loss_function="RMSEWithUncertainty",
        iterations=best_cfg["iterations"],
        learning_rate=0.06,
        depth=best_cfg["depth"],
        l2_leaf_reg=best_cfg["l2_leaf_reg"],
        random_seed=42,
        allow_writing_files=False,
        verbose=0,
    )
    m_test.fit(X_tr_test, y_tr_test, cat_features=CAT_FEATURES, verbose=False)
    pt = m_test.predict(X_all.loc[test_eval_mask])
    var_test = np.clip(pt[:, 1], 0.0, 4.0)
    pred_test_sec = np.clip(np.exp(pt[:, 0] + 0.5 * var_test), 1.0, 3600.0 * 240.0)
    assert not np.isnan(pred_test_sec).any()

    val_series = pd.Series(pred_val_sec / 3600.0, index=df_feat.loc[val_eval_mask, "job_id"].to_numpy())
    test_series = pd.Series(pred_test_sec / 3600.0, index=df_feat.loc[test_eval_mask, "job_id"].to_numpy())

    best_cfg["val_var_mean"] = float(np.mean(var_val))
    best_cfg["test_var_mean"] = float(np.mean(var_test))
    return (
        val_series.loc[val_job_ids].to_numpy(dtype=np.float64),
        test_series.loc[test_job_ids].to_numpy(dtype=np.float64),
        best_cfg,
    )


def main() -> None:
    t0 = time.time()
    print("[Gap1] Loading Helios features, raw splits, predictions, and baseline Pareto curves...")
    df_feat = pd.read_pickle(RESULTS_DIR / "helios_causal_features.pkl")
    raw_val = pd.read_csv(SPLITS_DIR / "validation" / "cluster_log.csv")
    raw_test = pd.read_csv(SPLITS_DIR / "test" / "cluster_log.csv")
    df_val_pred = pd.read_csv(RESULTS_DIR / "val_predictions.csv")
    df_test_pred = pd.read_csv(RESULTS_DIR / "test_predictions.csv")
    df_val_base = pd.read_csv(RESULTS_DIR / "val_pareto.csv")
    df_test_base = pd.read_csv(RESULTS_DIR / "test_pareto.csv")

    assert np.array_equal(raw_val["job_id"].to_numpy(), df_val_pred["job_id"].to_numpy())
    assert np.array_equal(raw_test["job_id"].to_numpy(), df_test_pred["job_id"].to_numpy())

    cut_val = df_feat.loc[df_feat["split"] == "validation", "submit_dt"].min()
    cut_test = df_feat.loc[df_feat["split"] == "test", "submit_dt"].min()

    df_val_feat = (
        df_feat[df_feat["split"] == "validation"]
        .set_index("job_id")
        .loc[df_val_pred["job_id"]]
        .reset_index()
    )
    df_test_feat = (
        df_feat[df_feat["split"] == "test"]
        .set_index("job_id")
        .loc[df_test_pred["job_id"]]
        .reset_index()
    )

    val_nw = df_val_base[df_val_base["policy"] == "no_wait"].iloc[0]
    test_nw = df_test_base[df_test_base["policy"] == "no_wait"].iloc[0]

    # 1. Fit CatBoost RMSEWithUncertainty (heteroscedastic lognormal)
    print("[Gap1] Training CatBoost RMSEWithUncertainty...")
    ln_unc_val_hr, ln_unc_test_hr, ln_unc_cfg = _fit_catboost_ln_unc(
        df_feat,
        df_val_pred["job_id"].to_numpy(),
        df_test_pred["job_id"].to_numpy(),
        cut_val,
        cut_test,
    )
    df_val_pred["pred_catboost_ln_unc_hr"] = ln_unc_val_hr
    df_test_pred["pred_catboost_ln_unc_hr"] = ln_unc_test_hr
    df_val_pred.to_csv(RESULTS_DIR / "val_predictions_deep.csv", index=False)
    df_test_pred.to_csv(RESULTS_DIR / "test_predictions_deep.csv", index=False)

    # 2. Controlled mechanism synthetic predictors on test (scale calibrated strictly via validation stats)
    t_val_hr = df_val_feat["runtime_hr"].to_numpy(dtype=np.float64)
    w_val = df_val_feat["resource_weight"].to_numpy(dtype=np.float64)
    total_val_cost = float(np.sum(w_val * t_val_hr))
    mu_val = float(np.mean(t_val_hr))

    t_test_hr = df_test_feat["runtime_hr"].to_numpy(dtype=np.float64)
    rng = np.random.default_rng(42)
    z = rng.normal(0.0, 1.0, size=len(t_test_hr))
    mech_preds_test: Dict[str, np.ndarray] = {
        "shrunk_oracle_p05": (t_test_hr ** 0.5) * (total_val_cost / float(np.sum(w_val * (t_val_hr ** 0.5)))),
        "shrunk_oracle_p03": (t_test_hr ** 0.3) * (total_val_cost / float(np.sum(w_val * (t_val_hr ** 0.3)))),
        "shrunk_linear_025": np.clip(0.25 * t_test_hr + 0.75 * mu_val, 1e-4, None),
        "lognormal_unbiased_s1": np.clip(t_test_hr * np.exp(1.0 * z - 0.5), 1e-4, 240.0),
        "catboost_ln_unc": ln_unc_test_hr,
    }

    pred_metric_rows: List[Dict[str, Any]] = []
    for name, arr in mech_preds_test.items():
        pred_metric_rows.append(compute_prediction_metrics(df_test_feat, arr, "test", name))

    # 3. Run gamma tuning on validation (gamma in [1.3, 1.6, 2.0]; gamma=1.0 reused from val_pareto.csv)
    max_workers = min(6, os.cpu_count() or 4)
    val_tasks = []
    for base in POWER_BASES:
        pred_v = df_val_pred[f"pred_{base}_hr"].to_numpy(dtype=np.float64)
        for gamma in GAMMA_GRID:
            if gamma == 1.0:
                continue
            raw_v = np.clip(pred_v, 1e-4, 240.0) ** gamma
            scaled_v = raw_v * (total_val_cost / float(np.sum(w_val * raw_v)))
            label = f"{base}_g{gamma:.1f}"
            for alpha in BASE_ALPHA_GRID:
                val_tasks.append(("validation", label, float(alpha), raw_val, scaled_v, 64, label))

    print(f"[Gap1] Running {len(val_tasks)} validation power-law calibration sims on {max_workers} workers...")
    val_rows: List[Dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as ex:
        for row in ex.map(_native_worker, val_tasks):
            val_rows.append(row)

    df_val_pow = _add_rel_metrics(pd.DataFrame(val_rows), float(val_nw["total_cloud_cost"]), float(val_nw["avg_jct_hr"]))
    gamma_sel_rows: List[Dict[str, Any]] = []
    best_gamma_by_base: Dict[str, float] = {}
    for base in POWER_BASES:
        best_score = -1e9
        best_g = 1.0
        for gamma in GAMMA_GRID:
            if gamma == 1.0:
                sub = df_val_base[df_val_base["policy"] == base].copy()
            else:
                sub = df_val_pow[df_val_pow["policy"] == f"{base}_g{gamma:.1f}"].copy()
            interp = _monotone_pareto_interp(sub, [2.0, 5.0])
            mean_sav = 0.5 * (interp[2.0] + interp[5.0])
            gamma_sel_rows.append(
                {
                    "base_predictor": base,
                    "gamma": float(gamma),
                    "val_sav_2pct": float(interp[2.0]),
                    "val_sav_5pct": float(interp[5.0]),
                    "val_mean_2_5_sav": float(mean_sav),
                }
            )
            if mean_sav > best_score:
                best_score = mean_sav
                best_g = float(gamma)
        best_gamma_by_base[base] = best_g

    df_gamma_sel = pd.DataFrame(gamma_sel_rows)
    df_gamma_sel.to_csv(RESULTS_DIR / "gap1_gamma_val_selection.csv", index=False)
    print("[Gap1] Validation gamma selection:\n", df_gamma_sel.to_string(index=False))

    # 4. Build test tasks for mechanism predictors + catboost_ln_unc + tuned power-law models
    test_tasks = []
    ln_unc_scale = total_val_cost / float(np.sum(w_val * ln_unc_val_hr))
    for name, arr in mech_preds_test.items():
        if name == "catboost_ln_unc":
            for alpha in BASE_ALPHA_GRID:
                test_tasks.append(("test", name, float(alpha * ln_unc_scale), raw_test, arr, 64, name))
        else:
            for alpha in BASE_ALPHA_GRID:
                test_tasks.append(("test", name, float(alpha), raw_test, arr, 64, name))

    for base, gamma in best_gamma_by_base.items():
        if gamma == 1.0:
            # Copy prediction metrics row cleanly for gamma == 1.0; Pareto curve is identical to base in test_pareto.csv
            continue
        pred_v = df_val_pred[f"pred_{base}_hr"].to_numpy(dtype=np.float64)
        pred_t = df_test_pred[f"pred_{base}_hr"].to_numpy(dtype=np.float64)
        raw_v = np.clip(pred_v, 1e-4, 240.0) ** gamma
        scale = total_val_cost / float(np.sum(w_val * raw_v))
        arr_t = (np.clip(pred_t, 1e-4, 240.0) ** gamma) * scale
        pred_metric_rows.append(compute_prediction_metrics(df_test_feat, arr_t, "test", f"{base}_pow_g{gamma:.1f}"))
        for alpha in BASE_ALPHA_GRID:
            test_tasks.append(("test", f"{base}_pow", float(alpha), raw_test, arr_t, 64, f"{base}_pow_g{gamma:.1f}"))

    print(f"[Gap1] Running {len(test_tasks)} test Pareto sims on {max_workers} workers...")
    test_rows: List[Dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as ex:
        for row in ex.map(_native_worker, test_tasks):
            test_rows.append(row)

    df_pred_metrics = pd.DataFrame(pred_metric_rows)
    df_pred_metrics.to_csv(RESULTS_DIR / "gap1_mechanism_pred_metrics.csv", index=False)

    df_test_new = _add_rel_metrics(pd.DataFrame(test_rows), float(test_nw["total_cloud_cost"]), float(test_nw["avg_jct_hr"]))
    keep_base_policies = [
        "no_wait",
        "resource_wait",
        "star_wait",
        "oracle_compute",
        "gaussian_e50",
        "gaussian_e100",
        "hist_median",
        "hist_mean",
        "catboost_log",
        "catboost_tweedie",
        "catboost_q80",
        "hybrid_star_cb",
    ]
    df_combined = pd.concat(
        [df_test_base[df_test_base["policy"].isin(keep_base_policies)], df_test_new],
        ignore_index=True,
    )
    # If any base chose gamma=1.0, add an alias copy for clean lookup
    alias_frames = []
    for base, gamma in best_gamma_by_base.items():
        if gamma == 1.0:
            sub_alias = df_test_base[df_test_base["policy"] == base].copy()
            sub_alias["policy"] = f"{base}_pow"
            alias_frames.append(sub_alias)
    if alias_frames:
        df_combined = pd.concat([df_combined] + alias_frames, ignore_index=True)

    df_combined.to_csv(RESULTS_DIR / "gap1_mechanism_pareto.csv", index=False)

    matched_rows: List[Dict[str, Any]] = []
    oracle_interp = _monotone_pareto_interp(df_combined[df_combined["policy"] == "oracle_compute"], [1.0, 2.0, 5.0, 10.0])
    for pol in df_combined["policy"].unique():
        if pol == "no_wait":
            continue
        sub = df_combined[df_combined["policy"] == pol]
        interp = _monotone_pareto_interp(sub, [1.0, 2.0, 5.0, 10.0])
        matched_rows.append(
            {
                "policy": pol,
                "sav_at_1pct_jct": float(interp[1.0]),
                "sav_at_2pct_jct": float(interp[2.0]),
                "sav_at_5pct_jct": float(interp[5.0]),
                "sav_at_10pct_jct": float(interp[10.0]),
                "oracle_retention_2pct": float(100.0 * interp[2.0] / oracle_interp[2.0]) if oracle_interp[2.0] > 0 else np.nan,
                "oracle_retention_5pct": float(100.0 * interp[5.0] / oracle_interp[5.0]) if oracle_interp[5.0] > 0 else np.nan,
            }
        )
    df_matched = pd.DataFrame(matched_rows).sort_values("sav_at_5pct_jct", ascending=False)
    df_matched.to_csv(RESULTS_DIR / "gap1_mechanism_matched_jct.csv", index=False)

    protocol = {
        "catboost_ln_unc_cfg": ln_unc_cfg,
        "best_gamma_by_base": best_gamma_by_base,
        "gamma_grid": GAMMA_GRID,
        "warmup_jobs": WARMUP_JOBS,
        "cluster_size": 64,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    with open(RESULTS_DIR / "gap1_deep_protocol.json", "w", encoding="utf-8") as f:
        json.dump(protocol, f, indent=2)

    print("[Gap1] Matched-JCT Summary on Helios 64-node test:")
    print(df_matched.to_string(index=False))
    print(f"[Gap1] Finished in {protocol['elapsed_sec']}s")


if __name__ == "__main__":
    main()
