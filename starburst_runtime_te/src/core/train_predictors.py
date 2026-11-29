"""Train and evaluate strictly causal submission-time runtime predictors."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from scipy.stats import spearmanr
from sklearn.metrics import r2_score

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.data_features import (  # noqa: E402
    ALL_MODEL_FEATURES,
    CAT_FEATURES,
    SHRINKAGE_MS,
    build_and_cache_features,
    get_split_training_masks,
)
from core.paths import PROJECT_ROOT as BASE_DIR, RESULTS_DIR  # noqa: E402


def compute_prediction_metrics(
    df_split: pd.DataFrame, pred_hr: np.ndarray, split_name: str, predictor_name: str
) -> Dict[str, object]:
    """Compute accuracy, ranking, heavy-tail capture, and shrinkage metrics."""
    true_hr = df_split["runtime_hr"].to_numpy(dtype=np.float64)
    true_cost = df_split["true_cost"].to_numpy(dtype=np.float64)
    weight = df_split["resource_weight"].to_numpy(dtype=np.float64)

    pred_hr = np.asarray(pred_hr, dtype=np.float64)
    pred_cost = weight * pred_hr

    true_min = true_hr * 60.0
    pred_min = pred_hr * 60.0
    abs_err_min = np.abs(pred_min - true_min)

    true_log = np.log1p(true_hr * 3600.0)
    pred_log = np.log1p(np.maximum(0.0, pred_hr) * 3600.0)

    n = len(true_hr)
    k10 = max(1, int(math.ceil(0.10 * n))) if "math" in globals() else max(1, int(np.ceil(0.10 * n)))
    true_top_idx = set(np.argsort(true_cost)[-k10:].tolist())
    pred_top_idx = np.argsort(pred_cost)[-k10:]
    pred_top_set = set(pred_top_idx.tolist())

    top10_recall = len(true_top_idx & pred_top_set) / float(len(true_top_idx))
    total_true_cost = float(true_cost.sum())
    top10_gpu_hours_captured = (
        float(true_cost[pred_top_idx].sum()) / total_true_cost if total_true_cost > 0 else 0.0
    )

    sp_rt = float(spearmanr(true_hr, pred_hr).statistic)
    sp_cost = float(spearmanr(true_cost, pred_cost).statistic)

    mean_true = float(true_hr.mean())
    mean_pred = float(pred_hr.mean())

    return {
        "split": split_name,
        "predictor": predictor_name,
        "n_jobs": int(n),
        "mae_min": float(abs_err_min.mean()),
        "median_ae_min": float(np.median(abs_err_min)),
        "rmse_min": float(np.sqrt(np.mean((pred_min - true_min) ** 2))),
        "r2_raw": float(r2_score(true_hr, pred_hr)),
        "r2_log1p": float(r2_score(true_log, pred_log)),
        "spearman_runtime": sp_rt,
        "spearman_cost": sp_cost,
        "top10_cost_recall": float(top10_recall),
        "top10_gpu_hours_captured": float(top10_gpu_hours_captured),
        "mean_pred_hr": mean_pred,
        "mean_true_hr": mean_true,
        "mean_pred_to_true_ratio": float(mean_pred / mean_true) if mean_true > 0 else 0.0,
    }


def _prepare_xy(df: pd.DataFrame) -> pd.DataFrame:
    x = df[ALL_MODEL_FEATURES].copy()
    for c in CAT_FEATURES:
        x[c] = x[c].astype(str)
    return x


def _gaussian_noise(true_hr: np.ndarray, e: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.maximum(0.0, true_hr + rng.normal(loc=0.0, scale=e * true_hr))


def train_and_evaluate() -> None:
    t_start = time.perf_counter()
    cache_path = RESULTS_DIR / "helios_causal_features.pkl"
    if cache_path.exists():
        df = pd.read_pickle(cache_path)
        # Recompute meta cleanly from dataframe
        cut_val = df.loc[df["split"] == "validation", "submit_dt"].min()
        cut_test = df.loc[df["split"] == "test", "submit_dt"].min()
        meta = {
            "total_jobs": int(len(df)),
            "train_jobs": int((df["split"] == "train").sum()),
            "val_jobs": int((df["split"] == "validation").sum()),
            "test_jobs": int((df["split"] == "test").sum()),
            "cut_val": str(cut_val),
            "cut_test": str(cut_test),
            "val_train_boundary_dropped": int(((df["split"] == "train") & (df["end_dt"] >= cut_val)).sum()),
            "test_train_boundary_dropped": int((df["split"].isin(["train", "validation"]) & (df["end_dt"] >= cut_test)).sum()),
        }
    else:
        df, meta = build_and_cache_features(RESULTS_DIR)

    cut_val = pd.Timestamp(meta["cut_val"])
    cut_test = pd.Timestamp(meta["cut_test"])
    val_train_mask, test_train_mask = get_split_training_masks(df, cut_val, cut_test)
    val_mask = df["split"] == "validation"
    test_mask = df["split"] == "test"

    df_val_tr = df.loc[val_train_mask].copy()
    df_val = df.loc[val_mask].copy()
    df_test_tr = df.loc[test_train_mask].copy()
    df_test = df.loc[test_mask].copy()

    x_val_tr = _prepare_xy(df_val_tr)
    x_val = _prepare_xy(df_val)
    x_test_tr = _prepare_xy(df_test_tr)
    x_test = _prepare_xy(df_test)

    y_val_tr_log = np.log1p(df_val_tr["duration_sec"].to_numpy(dtype=np.float64))
    y_val_log = np.log1p(df_val["duration_sec"].to_numpy(dtype=np.float64))
    y_test_tr_log = np.log1p(df_test_tr["duration_sec"].to_numpy(dtype=np.float64))

    y_val_tr_hr = np.clip(df_val_tr["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)
    y_val_hr = np.clip(df_val["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)
    y_test_tr_hr = np.clip(df_test_tr["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)

    val_preds: Dict[str, np.ndarray] = {}
    test_preds: Dict[str, np.ndarray] = {}

    # 1. Hist-Median
    val_preds["hist_median"] = df_val["hist_median_hr"].to_numpy(dtype=np.float64)
    test_preds["hist_median"] = df_test["hist_median_hr"].to_numpy(dtype=np.float64)

    # 2. Hist-Mean: tune m on validation by Spearman(pred_cost, true_cost), tie-break MAE
    hist_mean_val_scores = []
    for m in SHRINKAGE_MS:
        col = f"hist_mean_hr_m{m}"
        met = compute_prediction_metrics(df_val, df_val[col].to_numpy(dtype=np.float64), "validation", col)
        hist_mean_val_scores.append((m, met["spearman_cost"], -met["mae_min"], met))
    hist_mean_val_scores.sort(key=lambda item: (item[1], item[2]), reverse=True)
    best_m = hist_mean_val_scores[0][0]
    best_m_col = f"hist_mean_hr_m{best_m}"
    val_preds["hist_mean"] = df_val[best_m_col].to_numpy(dtype=np.float64)
    test_preds["hist_mean"] = df_test[best_m_col].to_numpy(dtype=np.float64)

    # 3. CatBoost-Log (RMSE on log1p(duration_sec))
    best_log_cfg = None
    best_log_score = float("inf")
    best_log_iter = 100
    best_log_val_pred = None
    for depth, l2 in ((6, 3.0), (6, 10.0), (8, 10.0)):
        model = CatBoostRegressor(
            loss_function="RMSE",
            iterations=1500,
            learning_rate=0.05,
            depth=depth,
            l2_leaf_reg=l2,
            random_seed=42,
            allow_writing_files=False,
            verbose=False,
        )
        model.fit(
            x_val_tr,
            y_val_tr_log,
            cat_features=CAT_FEATURES,
            eval_set=(x_val, y_val_log),
            early_stopping_rounds=80,
            verbose=False,
        )
        val_loss = float(model.get_best_score()["validation"]["RMSE"])
        if val_loss < best_log_score:
            best_log_score = val_loss
            best_log_cfg = (depth, l2)
            best_log_iter = max(50, int(model.get_best_iteration()) + 1)
            best_log_val_pred = np.expm1(model.predict(x_val)).clip(min=1.0) / 3600.0

    val_preds["catboost_log"] = best_log_val_pred
    cb_log_final = CatBoostRegressor(
        loss_function="RMSE",
        iterations=best_log_iter,
        learning_rate=0.05,
        depth=best_log_cfg[0],
        l2_leaf_reg=best_log_cfg[1],
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    cb_log_final.fit(x_test_tr, y_test_tr_log, cat_features=CAT_FEATURES, verbose=False)
    test_preds["catboost_log"] = np.expm1(cb_log_final.predict(x_test)).clip(min=1.0) / 3600.0

    # 4. CatBoost-Tweedie directly on duration_hr
    best_tw_cfg = None
    best_tw_score = float("inf")
    best_tw_iter = 100
    best_tw_val_pred = None
    for vp in (1.5, 1.8):
        for depth in (6, 8):
            loss_fn = f"Tweedie:variance_power={vp}"
            model = CatBoostRegressor(
                loss_function=loss_fn,
                iterations=1500,
                learning_rate=0.05,
                depth=depth,
                l2_leaf_reg=5.0,
                random_seed=42,
                allow_writing_files=False,
                verbose=False,
            )
            model.fit(
                x_val_tr,
                y_val_tr_hr,
                cat_features=CAT_FEATURES,
                eval_set=(x_val, y_val_hr),
                early_stopping_rounds=80,
                verbose=False,
            )
            val_metrics_dict = model.get_best_score()["validation"]
            val_loss = float(next(iter(val_metrics_dict.values())))
            if val_loss < best_tw_score:
                best_tw_score = val_loss
                best_tw_cfg = (vp, depth)
                best_tw_iter = max(50, int(model.get_best_iteration()) + 1)
                best_tw_val_pred = np.clip(model.predict(x_val), 1.0 / 3600.0, None)

    val_preds["catboost_tweedie"] = best_tw_val_pred
    cb_tw_final = CatBoostRegressor(
        loss_function=f"Tweedie:variance_power={best_tw_cfg[0]}",
        iterations=best_tw_iter,
        learning_rate=0.05,
        depth=best_tw_cfg[1],
        l2_leaf_reg=5.0,
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    cb_tw_final.fit(x_test_tr, y_test_tr_hr, cat_features=CAT_FEATURES, verbose=False)
    test_preds["catboost_tweedie"] = np.clip(cb_tw_final.predict(x_test), 1.0 / 3600.0, None)

    # 5. CatBoost-Q80 on log1p(duration_sec)
    best_q_cfg = None
    best_q_score = float("inf")
    best_q_iter = 100
    best_q_val_pred = None
    for depth, l2 in ((6, 3.0), (6, 10.0), (8, 10.0)):
        model = CatBoostRegressor(
            loss_function="Quantile:alpha=0.80",
            iterations=1500,
            learning_rate=0.05,
            depth=depth,
            l2_leaf_reg=l2,
            random_seed=42,
            allow_writing_files=False,
            verbose=False,
        )
        model.fit(
            x_val_tr,
            y_val_tr_log,
            cat_features=CAT_FEATURES,
            eval_set=(x_val, y_val_log),
            early_stopping_rounds=80,
            verbose=False,
        )
        val_metrics_dict = model.get_best_score()["validation"]
        val_loss = float(next(iter(val_metrics_dict.values())))
        if val_loss < best_q_score:
            best_q_score = val_loss
            best_q_cfg = (depth, l2)
            best_q_iter = max(50, int(model.get_best_iteration()) + 1)
            best_q_val_pred = np.expm1(model.predict(x_val)).clip(min=1.0) / 3600.0

    val_preds["catboost_q80"] = best_q_val_pred
    cb_q_final = CatBoostRegressor(
        loss_function="Quantile:alpha=0.80",
        iterations=best_q_iter,
        learning_rate=0.05,
        depth=best_q_cfg[0],
        l2_leaf_reg=best_q_cfg[1],
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    cb_q_final.fit(x_test_tr, y_test_tr_log, cat_features=CAT_FEATURES, verbose=False)
    test_preds["catboost_q80"] = np.expm1(cb_q_final.predict(x_test)).clip(min=1.0) / 3600.0

    # 6. Appendix A.6 Gaussian synthetic noise
    val_true_hr = df_val["runtime_hr"].to_numpy(dtype=np.float64)
    test_true_hr = df_test["runtime_hr"].to_numpy(dtype=np.float64)
    for e_label, e_val in (("gaussian_e50", 0.5), ("gaussian_e100", 1.0)):
        val_preds[e_label] = _gaussian_noise(val_true_hr, e_val, seed=42)
        test_preds[e_label] = _gaussian_noise(test_true_hr, e_val, seed=42)
        for extra_seed in (43, 44):
            test_preds[f"{e_label}_s{extra_seed}"] = _gaussian_noise(test_true_hr, e_val, seed=extra_seed)

    # Save predictions CSVs
    def _build_pred_df(df_sub: pd.DataFrame, preds: Dict[str, np.ndarray]) -> pd.DataFrame:
        out = pd.DataFrame(
            {
                "job_id": df_sub["job_id"].to_numpy(),
                "user": df_sub["user"].to_numpy(),
                "vc": df_sub["vc"].to_numpy(),
                "gpu_num": df_sub["gpu_num"].to_numpy(),
                "cpu_num": df_sub["cpu_num"].to_numpy(),
                "node_num": df_sub["node_num"].to_numpy(),
                "resource_weight": df_sub["resource_weight"].to_numpy(),
                "true_runtime_hr": df_sub["runtime_hr"].to_numpy(),
                "true_cost": df_sub["true_cost"].to_numpy(),
            }
        )
        for k, v in preds.items():
            out[f"pred_{k}_hr"] = v
        return out

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    _build_pred_df(df_val, val_preds).to_csv(RESULTS_DIR / "val_predictions.csv", index=False)
    _build_pred_df(df_test, test_preds).to_csv(RESULTS_DIR / "test_predictions.csv", index=False)

    # Compute metrics
    metric_rows: List[Dict[str, object]] = []
    main_predictors = [
        "gaussian_e50",
        "gaussian_e100",
        "hist_median",
        "hist_mean",
        "catboost_log",
        "catboost_tweedie",
        "catboost_q80",
    ]
    for pname in main_predictors:
        metric_rows.append(compute_prediction_metrics(df_val, val_preds[pname], "validation", pname))
        metric_rows.append(compute_prediction_metrics(df_test, test_preds[pname], "test", pname))

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(RESULTS_DIR / "prediction_metrics.csv", index=False)

    # Decile calibration on test
    deciles = pd.qcut(df_test["runtime_hr"], q=10, labels=False)
    dec_rows = []
    for d in range(10):
        mask = deciles == d
        row = {
            "decile": int(d + 1),
            "n_jobs": int(mask.sum()),
            "true_mean_min": float(df_test.loc[mask, "runtime_hr"].mean() * 60.0),
            "true_median_min": float(df_test.loc[mask, "runtime_hr"].median() * 60.0),
        }
        for pname in main_predictors:
            vals_min = test_preds[pname][mask.to_numpy()] * 60.0
            row[f"{pname}_mean_min"] = float(np.mean(vals_min))
            row[f"{pname}_median_min"] = float(np.median(vals_min))
        dec_rows.append(row)
    pd.DataFrame(dec_rows).to_csv(RESULTS_DIR / "decile_calibration.csv", index=False)

    # Validation alpha scaling factor = mean(true_val) / mean(pred_val)
    val_true_mean = float(val_true_hr.mean())
    alpha_scales = {
        pname: float(val_true_mean / np.mean(val_preds[pname]))
        for pname in main_predictors
    }

    selection_info = {
        "dataset_meta": meta,
        "best_hist_mean_m": int(best_m),
        "hist_mean_val_candidates": [
            {"m": int(m), "spearman_cost": float(sp), "mae_min": float(-neg_mae)}
            for m, sp, neg_mae, _ in hist_mean_val_scores
        ],
        "catboost_log": {"depth": best_log_cfg[0], "l2_leaf_reg": best_log_cfg[1], "best_iter": best_log_iter, "val_rmse_log": best_log_score},
        "catboost_tweedie": {"variance_power": best_tw_cfg[0], "depth": best_tw_cfg[1], "best_iter": best_tw_iter, "val_tweedie_loss": best_tw_score},
        "catboost_q80": {"depth": best_q_cfg[0], "l2_leaf_reg": best_q_cfg[1], "best_iter": best_q_iter, "val_quantile_loss": best_q_score},
        "alpha_scales_from_val": alpha_scales,
        "elapsed_seconds": round(time.perf_counter() - t_start, 2),
    }
    (RESULTS_DIR / "predictor_selection.json").write_text(
        json.dumps(selection_info, indent=2), encoding="utf-8"
    )
    print("Trained predictors in", selection_info["elapsed_seconds"], "s")
    print(metrics_df[metrics_df["split"] == "test"].to_string(index=False))


if __name__ == "__main__":
    train_and_evaluate()
