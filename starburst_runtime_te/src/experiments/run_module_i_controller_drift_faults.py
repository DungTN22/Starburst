"""Module I: Guardrail Feed-Forward PI (fixing s > 1.4 overload), Distribution Drift Retraining & Infrastructure Faults."""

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
from catboost import CatBoostRegressor
from scipy.stats import spearmanr

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.data_features import ALL_MODEL_FEATURES, CAT_FEATURES  # noqa: E402
from core.eval_utils import evaluate_envelope_under_cap, evaluate_val_frozen_policy  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR, RESULTS_DIR  # noqa: E402
from core.realism_sim import run_overload_safe_pi_sim, run_realistic_starburst_sim  # noqa: E402
from core.sim_runner import (  # noqa: E402
    align_predictions_by_id,
    build_jobs_from_df,
    run_adaptive_compute_wait_sim,
    run_hybrid_star_sim,
)
from experiments.run_experiments import BASE_ALPHA_GRID, STAR_GRID, WARMUP_JOBS  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
HELIOS_NODES = [32, 40, 48, 56, 64, 72, 80, 96]
PHILLY_NODES = [28, 36, 44]
_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def _i1_worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    kind = task["kind"]
    cs = int(task["cluster_size"])
    if kind == "no_wait":
        res = run_hybrid_star_sim(jobs=jobs, cluster_size=cs, beta=0.0, init_alpha=0.0, preempt_cloud_ratio=-1.0, long_job_thres=-1.0, include_first_cloud_seg_on_retimeout=True, symmetric_warmup_cohort=True, warmup_jobs=WARMUP_JOBS)
    elif kind == "old_pi":
        res = run_adaptive_compute_wait_sim(jobs=jobs, cluster_size=cs, target_jct_inc=float(task["tgt"]), init_alpha=float(task["init_alpha"]), kp=2.0, ki=0.25, window_jobs=150, warmup_jobs=WARMUP_JOBS)
    elif kind == "guardrail_pi":
        res = run_overload_safe_pi_sim(jobs=jobs, cluster_size=cs, target_jct_inc=float(task["tgt"]), init_alpha=float(task["init_alpha"]), kp=2.0, ki=0.25, k_ff_queue=float(task.get("k_ff", 7.0)), brake_power=float(task.get("brake_p", 2.2)), window_jobs=150, warmup_jobs=WARMUP_JOBS)
    else:
        raise ValueError(kind)
    st = res["summary_stats"]
    return {
        **task["meta"],
        "cluster_size": cs,
        "total_cloud_cost": float(st["total_cloud_cost"]),
        "avg_jct_hr": float(st["avg_jct"]),
        "p90_jct_hr": float(st["90_jct"]),
        "offered_load_s": float(st.get("offered_load_s", 0.0)),
        "max_win_wait_pct": float(st.get("max_win_wait_pct", 0.0)),
        "mean_brake": float(st.get("mean_brake", 1.0)),
        "pct_braked": float(st.get("pct_braked", 0.0)),
    }


def _i3_worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    res = run_realistic_starburst_sim(
        jobs=jobs,
        cluster_size=64,
        beta=float(task["beta"]),
        init_alpha=float(task["init_alpha"]),
        preempt_cloud_ratio=float(task["preempt_cloud_ratio"]),
        long_job_thres=float(task["long_job_thres"]),
        cost_gate_threshold=float(task.get("cost_gate", 0.0)),
        include_first_cloud_seg_on_retimeout=True,
        node_mtbf_hr=float(task.get("mtbf_hr", 0.0)),
        node_mttr_hr=float(task.get("mttr_hr", 0.0)),
        straggler_prob=float(task.get("strag_p", 0.0)),
        straggler_mult=float(task.get("strag_m", 2.0)),
        spot_revocation_rate_per_hr=float(task.get("spot_rev", 0.0)),
        cloud_boot_delay_hr=float(task.get("boot_min", 0.0)) / 60.0,
        fault_seed=2026,
        symmetric_warmup_cohort=True,
        warmup_jobs=WARMUP_JOBS,
    )
    st = res["summary_stats"]
    return {
        **task["meta"],
        "factor": float(task["factor"]),
        "total_cloud_cost": float(st.get("total_market_cost", st["total_cloud_cost"])),
        "avg_jct_hr": float(st.get("avg_real_jct", st["avg_jct"])),
        "node_fault_restarts": int(st.get("node_fault_restarts", 0)),
        "straggler_jobs": int(st.get("straggler_jobs", 0)),
        "spot_revocations": int(st.get("spot_revocations", 0)),
    }


def _run_drift_retraining(h_test_raw: pd.DataFrame, h_test_pred_static: np.ndarray) -> pd.DataFrame:
    """I2: Compare frozen CatBoost-Tweedie vs expanding-history causal refits across 4 equal-count test quartiles (exact same hyperparams)."""
    df_feat = pd.read_pickle(RESULTS_DIR / "helios_causal_features.pkl")
    df_feat["submit_dt_p"] = pd.to_datetime(df_feat["submit_dt"])
    df_feat["end_dt_p"] = pd.to_datetime(df_feat["end_dt"])

    test_df = df_feat[df_feat["split"] == "test"].sort_values("submit_dt_p").reset_index(drop=True)
    test_df["job_id"] = test_df["job_id"].astype(str)
    # Attach static test predictions aligned by job_id
    st_df = pd.DataFrame({"job_id": h_test_raw["job_id"].astype(str), "pred_static": h_test_pred_static})
    test_df = test_df.merge(st_df, on="job_id", how="left")

    n_t = len(test_df)
    bins = np.linspace(0, n_t, 5, dtype=int)
    test_df["chunk"] = 0
    for q in range(4):
        test_df.loc[bins[q] : bins[q + 1] - 1, "chunk"] = q

    rolling_preds = np.zeros(n_t, dtype=np.float64)
    # Q1 uses frozen model; Q2..Q4 retrain strictly on end_dt < quartile_start with identical Tweedie(vp=1.5, depth=6, l2=5, iter=127)
    rolling_preds[bins[0] : bins[1]] = test_df.loc[bins[0] : bins[1] - 1, "pred_static"].to_numpy()
    for q in range(1, 4):
        c_start = test_df.loc[bins[q], "submit_dt_p"]
        tr_mask = (df_feat["split"].isin(["train", "validation", "test"])) & (df_feat["end_dt_p"] < c_start)
        x_tr = df_feat.loc[tr_mask, ALL_MODEL_FEATURES]
        y_tr = np.clip(df_feat.loc[tr_mask, "runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)
        cb = CatBoostRegressor(loss_function="Tweedie:variance_power=1.5", iterations=127, learning_rate=0.05, depth=6, l2_leaf_reg=5.0, random_seed=42, allow_writing_files=False, verbose=False)
        cb.fit(x_tr, y_tr, cat_features=CAT_FEATURES, verbose=False)
        idx_sl = slice(bins[q], bins[q + 1])
        rolling_preds[idx_sl] = np.clip(cb.predict(test_df.iloc[idx_sl][ALL_MODEL_FEATURES]), 1.0 / 3600.0, None)

    test_df["pred_rolling"] = rolling_preds
    rows = []
    for q in range(4):
        sub = test_df[test_df["chunk"] == q]
        true_hr = sub["runtime_hr"].to_numpy(dtype=np.float64)
        w = sub["resource_weight"].to_numpy(dtype=np.float64)
        p_s = sub["pred_static"].to_numpy(dtype=np.float64)
        p_r = sub["pred_rolling"].to_numpy(dtype=np.float64)
        top10 = true_hr >= np.percentile(true_hr, 90)
        rows.append(
            {
                "quarter": f"Q{q+1}",
                "n_jobs": len(sub),
                "true_top10_min": float(np.mean(true_hr[top10]) * 60.0),
                "static_spearman_cost": float(spearmanr(w * true_hr, w * p_s).statistic),
                "rolling_spearman_cost": float(spearmanr(w * true_hr, w * p_r).statistic),
                "static_top10_min": float(np.mean(p_s[top10]) * 60.0),
                "rolling_top10_min": float(np.mean(p_r[top10]) * 60.0),
                "static_mae_min": float(np.mean(np.abs(p_s - true_hr)) * 60.0),
                "rolling_mae_min": float(np.mean(np.abs(p_r - true_hr)) * 60.0),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    t0 = time.perf_counter()
    b_proto = json.loads((RESULTS_DIR / "b_adaptive_protocol.json").read_text(encoding="utf-8"))
    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale_h = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    tw_ir_h = float(g2_proto["best_selective_cfg"]["tweedie"]["init_ratio"])
    tw_gate_h = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])

    h_val_raw = pd.read_csv(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_raw = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    p_test_raw = pd.read_csv(RESULTS_DIR / "philly_test_raw.csv")
    h_tw_v = align_predictions_by_id(h_val_raw, pd.read_csv(RESULTS_DIR / "val_predictions.csv"), "pred_catboost_tweedie_hr")
    h_tw_t = align_predictions_by_id(h_test_raw, pd.read_csv(RESULTS_DIR / "test_predictions.csv"), "pred_catboost_tweedie_hr")
    p_tw_t = align_predictions_by_id(p_test_raw, pd.read_csv(RESULTS_DIR / "philly_test_predictions.csv"), "pred_catboost_tweedie_hr")

    # --- I2: Drift & causal weekly retraining ---
    print("[Module I2] Evaluating distribution drift & rolling causal retraining...")
    drift_df = _run_drift_retraining(h_test_raw, h_tw_t)
    drift_df.to_csv(RESULTS_DIR / "i2_drift_retraining_summary.csv", index=False)

    # --- I1: Guardrail Feed-Forward PI vs Old PI across Helios 32-96n & Philly 28-44n ---
    h_val_path = str(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_path = str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    p_test_path = str(RESULTS_DIR / "philly_test_raw.csv")
    tasks_i1: List[Dict[str, Any]] = []
    for tname, tag, path, nodes, pred, sf in [
        ("helios", "h_test", h_test_path, HELIOS_NODES, h_tw_t, b_proto["helios_val_static_factors"]["static_tweedie"]),
        ("philly", "p_test", p_test_path, PHILLY_NODES, p_tw_t, b_proto["philly_val_static_factors"]["static_tweedie"]),
    ]:
        for cs in nodes:
            tasks_i1.append({"df_tag": tag, "df_path": path, "kind": "no_wait", "cluster_size": cs, "meta": {"trace": tname, "policy": "no_wait", "target_pct": 0.0}})
            for tgt in (2.0, 5.0):
                ia = float(sf[str(tgt)])
                tasks_i1.append({"df_tag": tag, "df_path": path, "kind": "old_pi", "cluster_size": cs, "tgt": tgt / 100.0, "init_alpha": ia, "pred_arr": pred, "meta": {"trace": tname, "policy": f"old_pi_{int(tgt)}pct", "target_pct": tgt}})
                tasks_i1.append({"df_tag": tag, "df_path": path, "kind": "guardrail_pi", "cluster_size": cs, "tgt": tgt / 100.0, "init_alpha": ia, "k_ff": 8.0, "brake_p": 2.5, "pred_arr": pred, "meta": {"trace": tname, "policy": f"guardrail_pi_{int(tgt)}pct", "target_pct": tgt}})

    # --- I3: Infrastructure Node Faults + Stragglers + Spot Revocations (Helios 64n) ---
    regimes_i3 = [
        ("clean_infra", 0.0, 0.0, 0.0, 0.0, 0.0),
        ("fault_mtbf24_strag5", 24.0, 1.0, 0.05, 0.02, 2.0),
        ("fault_mtbf12_strag10", 12.0, 1.0, 0.10, 0.05, 2.0),
    ]
    tasks_i3: List[Dict[str, Any]] = []
    for sp, tag, path, a_tw, rlist in [("val", "h_val", h_val_path, h_tw_v, [regimes_i3[0]]), ("test", "h_test", h_test_path, h_tw_t, regimes_i3)]:
        for rname, mtbf, mttr, sp_prob, srev, boot_m in rlist:
            kw = {"mtbf_hr": mtbf, "mttr_hr": mttr, "strag_p": sp_prob, "strag_m": 2.0, "spot_rev": srev, "boot_min": boot_m}
            mbase = {"split": sp, "regime": rname}
            tasks_i3.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "factor": 0.0, **kw, "meta": {**mbase, "policy": "no_wait"}})
            for a in BASE_ALPHA_GRID:
                tasks_i3.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": float(a * tw_scale_h), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "factor": float(a * tw_scale_h), "pred_arr": a_tw, **kw, "meta": {**mbase, "policy": "catboost_tweedie"}})
            for b in STAR_GRID:
                tasks_i3.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": 0.0, "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": 0.0, "factor": float(b), **kw, "meta": {**mbase, "policy": "star_wait"}})
                tasks_i3.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": tw_ir_h * float(b), "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": tw_gate_h, "factor": float(b), "pred_arr": a_tw, **kw, "meta": {**mbase, "policy": "selective_hybrid_tweedie"}})

    print(f"[Module I1+I3] Running {len(tasks_i1)} PI + {len(tasks_i3)} Fault sims across {MAX_WORKERS} workers...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        df_i1 = pd.DataFrame(list(pool.map(_i1_worker, tasks_i1)))
        df_i3 = pd.DataFrame(list(pool.map(_i3_worker, tasks_i3)))

    nw1 = df_i1[df_i1["policy"] == "no_wait"].set_index(["trace", "cluster_size"])
    for idx, r in df_i1.iterrows():
        rc0 = float(nw1.loc[(r["trace"], r["cluster_size"]), "total_cloud_cost"])
        rj0 = float(nw1.loc[(r["trace"], r["cluster_size"]), "avg_jct_hr"])
        df_i1.loc[idx, "cost_savings_pct"] = 100.0 * (rc0 - r["total_cloud_cost"]) / rc0
        df_i1.loc[idx, "jct_increase_pct"] = 100.0 * (r["avg_jct_hr"] - rj0) / rj0
        df_i1.loc[idx, "cap_overshoot_pp"] = float(df_i1.loc[idx, "jct_increase_pct"] - r["target_pct"])
        df_i1.loc[idx, "win_overshoot_pp"] = float(r["max_win_wait_pct"] - r["target_pct"])
    df_i1.to_csv(RESULTS_DIR / "i1_guardrail_pi_summary.csv", index=False)

    nw3 = df_i3[df_i3["policy"] == "no_wait"].set_index(["split", "regime"])
    for idx, r in df_i3.iterrows():
        rc0 = float(nw3.loc[(r["split"], r["regime"]), "total_cloud_cost"])
        rj0 = float(nw3.loc[(r["split"], r["regime"]), "avg_jct_hr"])
        df_i3.loc[idx, "cost_savings_pct"] = 100.0 * (rc0 - r["total_cloud_cost"]) / rc0
        df_i3.loc[idx, "jct_increase_pct"] = 100.0 * (r["avg_jct_hr"] - rj0) / rj0

    i3_val = df_i3[(df_i3["split"] == "val") & (df_i3["policy"] != "no_wait")]
    i3_test = df_i3[(df_i3["split"] == "test") & (df_i3["policy"] != "no_wait")]
    i3_rows = []
    for (rname, pname), sub in i3_test.groupby(["regime", "policy"], as_index=False):
        sub_v = i3_val[i3_val["policy"] == pname]
        ev2 = evaluate_envelope_under_cap(sub, 2.0)
        ev5 = evaluate_envelope_under_cap(sub, 5.0)
        vf2 = evaluate_val_frozen_policy(sub_v, sub, 2.0)
        vf5 = evaluate_val_frozen_policy(sub_v, sub, 5.0)
        i3_rows.append(
            {
                "regime": rname,
                "policy": pname,
                "pareto_2pct": ev2["pareto_interp_pct"],
                "pareto_5pct": ev5["pareto_interp_pct"],
                "valfrozen_2pct": vf2["test_valfrozen_sav_pct"],
                "valfrozen_5pct": vf5["test_valfrozen_sav_pct"],
                "node_fault_restarts": int(sub["node_fault_restarts"].max()),
                "straggler_jobs": int(sub["straggler_jobs"].max()),
                "spot_revocations": int(sub["spot_revocations"].max()),
            }
        )
    pd.DataFrame(i3_rows).to_csv(RESULTS_DIR / "i3_infra_faults_summary.csv", index=False)
    print(f"[Module I DONE] Elapsed {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
