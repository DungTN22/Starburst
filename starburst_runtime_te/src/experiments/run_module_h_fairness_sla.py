"""Module H: User Fairness (Jain Index), Tail Latency (P95/P99), Short-Job Slowdown & High-Priority SLA."""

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
from core.paths import HELIOS_SPLITS_DIR, RESULTS_DIR  # noqa: E402
from core.realism_sim import run_realistic_starburst_sim  # noqa: E402
from core.sim_runner import align_predictions_by_id, build_jobs_from_df  # noqa: E402
from experiments.run_experiments import BASE_ALPHA_GRID, STAR_GRID, WARMUP_JOBS  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def _worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    res = run_realistic_starburst_sim(
        jobs=jobs,
        cluster_size=int(task["cluster_size"]),
        beta=float(task["beta"]),
        init_alpha=float(task["init_alpha"]),
        preempt_cloud_ratio=float(task["preempt_cloud_ratio"]),
        long_job_thres=float(task["long_job_thres"]),
        cost_gate_threshold=float(task.get("cost_gate", 0.0)),
        include_first_cloud_seg_on_retimeout=True,
        user_ids=task["user_ids"],
        priority_mask=task["priority_mask"],
        sla_mult=1.5,
        max_wait_high_prio_hr=task.get("max_wait_hp_hr"),
        user_wait_cap_mult=task.get("user_cap_mult"),
        symmetric_warmup_cohort=True,
        warmup_jobs=WARMUP_JOBS,
    )
    st = res["summary_stats"]
    return {
        **task["meta"],
        "factor": float(task["factor"]),
        "total_cloud_cost": float(st.get("total_market_cost", st["total_cloud_cost"])),
        "avg_jct_hr": float(st.get("avg_real_jct", st["avg_jct"])),
        "p95_jct_hr": float(st["p95_jct_hr"]),
        "p99_jct_hr": float(st["p99_jct_real_hr"]),
        "jain_fairness_idx": float(st["jain_fairness_idx"]),
        "worst10_user_inflation": float(st["worst10_user_inflation"]),
        "short_job_inflation": float(st["short_job_inflation"]),
        "long_job_inflation": float(st["long_job_inflation"]),
        "hp_sla_violation_pct": float(st["hp_sla_violation_pct"]),
    }


def _evaluate_fairness_at_target(
    sub_t: pd.DataFrame, sub_v: pd.DataFrame, nw_t: pd.Series, target_pct: float = 5.0
) -> Dict[str, Any]:
    ev = evaluate_envelope_under_cap(sub_t, target_pct)
    vf = evaluate_val_frozen_policy(sub_v, sub_t, target_pct)
    # If val-frozen fell back to zero wait (no feasible validation config), use exact no_wait row
    if float(vf["val_selected_factor"]) == 0.0 and abs(float(vf["test_valfrozen_sav_pct"])) < 1e-9:
        row_rep = nw_t
    else:
        best_idx = int((sub_t["factor"] - vf["val_selected_factor"]).abs().idxmin())
        row_rep = sub_t.loc[best_idx]
    return {
        "pareto_5pct": ev["pareto_interp_pct"],
        "valfrozen_5pct": vf["test_valfrozen_sav_pct"],
        "valfrozen_jct_5pct": vf["test_valfrozen_jct_pct"],
        "p95_jct_hr": float(row_rep["p95_jct_hr"]),
        "p99_jct_hr": float(row_rep["p99_jct_hr"]),
        "jain_fairness_idx": float(row_rep["jain_fairness_idx"]),
        "worst10_user_inflation": float(row_rep["worst10_user_inflation"]),
        "short_job_inflation": float(row_rep["short_job_inflation"]),
        "long_job_inflation": float(row_rep["long_job_inflation"]),
        "hp_sla_violation_pct": float(row_rep["hp_sla_violation_pct"]),
    }


def main() -> None:
    t0 = time.perf_counter()
    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale_h = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    tw_ir_h = float(g2_proto["best_selective_cfg"]["tweedie"]["init_ratio"])
    tw_gate_h = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])
    ph_proto = json.loads((RESULTS_DIR / "philly_protocol.json").read_text(encoding="utf-8"))
    tw_ir_p = float(ph_proto["best_selective_cfg"]["catboost_tweedie"]["init_ratio"])
    tw_gate_p = float(ph_proto["best_selective_cfg"]["catboost_tweedie"]["tau"])

    h_val_raw = pd.read_csv(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_raw = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    p_val_raw = pd.read_csv(RESULTS_DIR / "philly_val_raw.csv")
    p_test_raw = pd.read_csv(RESULTS_DIR / "philly_test_raw.csv")

    h_tw_v = align_predictions_by_id(h_val_raw, pd.read_csv(RESULTS_DIR / "val_predictions.csv"), "pred_catboost_tweedie_hr")
    h_tw_t = align_predictions_by_id(h_test_raw, pd.read_csv(RESULTS_DIR / "test_predictions.csv"), "pred_catboost_tweedie_hr")
    p_tw_v = align_predictions_by_id(p_val_raw, pd.read_csv(RESULTS_DIR / "philly_val_predictions.csv"), "pred_catboost_tweedie_hr")
    p_tw_t = align_predictions_by_id(p_test_raw, pd.read_csv(RESULTS_DIR / "philly_test_predictions.csv"), "pred_catboost_tweedie_hr")

    rng = np.random.default_rng(2026)
    configs = [
        ("helios", 64, str(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv"), str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv"), h_val_raw, h_test_raw, h_tw_v, h_tw_t, tw_scale_h, tw_ir_h, tw_gate_h),
        ("philly", 36, str(RESULTS_DIR / "philly_val_raw.csv"), str(RESULTS_DIR / "philly_test_raw.csv"), p_val_raw, p_test_raw, p_tw_v, p_tw_t, 1.0, tw_ir_p, tw_gate_p),
    ]

    tasks: List[Dict[str, Any]] = []
    for tname, cs, vp, tp, df_v, df_t, pred_v, pred_t, sc, ir, gate in configs:
        for sp, tag, path, df_sp, pred in [("val", f"{tname}_val", vp, df_v, pred_v), ("test", f"{tname}_test", tp, df_t, pred_t)]:
            uids = df_sp["user"].astype(str).tolist()
            # 20% deterministic high-priority interactive/SLA jobs
            hp_mask = (np.arange(len(df_sp)) % 5) == 0
            mbase = {"trace": tname, "split": sp, "cluster_size": cs}
            tasks.append({"df_tag": tag, "df_path": path, "cluster_size": cs, "beta": 0.0, "init_alpha": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "user_ids": uids, "priority_mask": hp_mask, "factor": 0.0, "pred_arr": None, "meta": {**mbase, "policy": "no_wait"}})
            for a in BASE_ALPHA_GRID:
                tasks.append({"df_tag": tag, "df_path": path, "cluster_size": cs, "beta": 0.0, "init_alpha": float(a * sc), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "user_ids": uids, "priority_mask": hp_mask, "factor": float(a * sc), "pred_arr": pred, "meta": {**mbase, "policy": "catboost_tweedie"}})
                tasks.append({"df_tag": tag, "df_path": path, "cluster_size": cs, "beta": 0.0, "init_alpha": float(a * sc), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "user_ids": uids, "priority_mask": hp_mask, "max_wait_hp_hr": 1.0 / 60.0, "user_cap_mult": 1.15, "factor": float(a * sc), "pred_arr": pred, "meta": {**mbase, "policy": "sla_fair_tweedie"}})
            for b in STAR_GRID:
                tasks.append({"df_tag": tag, "df_path": path, "cluster_size": cs, "beta": float(b), "init_alpha": 0.0, "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": 0.0, "user_ids": uids, "priority_mask": hp_mask, "factor": float(b), "pred_arr": None, "meta": {**mbase, "policy": "star_wait"}})
                tasks.append({"df_tag": tag, "df_path": path, "cluster_size": cs, "beta": float(b), "init_alpha": ir * float(b), "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": gate, "user_ids": uids, "priority_mask": hp_mask, "factor": float(b), "pred_arr": pred, "meta": {**mbase, "policy": "selective_hybrid_tweedie"}})

    print(f"[Module H] Running {len(tasks)} fairness/SLA sims across {MAX_WORKERS} workers...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        df = pd.DataFrame(list(pool.map(_worker, tasks)))

    nw = df[df["policy"] == "no_wait"].set_index(["trace", "split"])
    for idx, r in df.iterrows():
        rc0 = float(nw.loc[(r["trace"], r["split"]), "total_cloud_cost"])
        rj0 = float(nw.loc[(r["trace"], r["split"]), "avg_jct_hr"])
        df.loc[idx, "cost_savings_pct"] = 100.0 * (rc0 - r["total_cloud_cost"]) / rc0
        df.loc[idx, "jct_increase_pct"] = 100.0 * (r["avg_jct_hr"] - rj0) / rj0

    out_rows = []
    for tname in ("helios", "philly"):
        nw_t = nw.loc[(tname, "test")]
        out_rows.append(
            {
                "trace": tname,
                "policy": "no_wait",
                "pareto_5pct": 0.0,
                "valfrozen_5pct": 0.0,
                "valfrozen_jct_5pct": 0.0,
                "p95_jct_hr": float(nw_t["p95_jct_hr"]),
                "p99_jct_hr": float(nw_t["p99_jct_hr"]),
                "jain_fairness_idx": float(nw_t["jain_fairness_idx"]),
                "worst10_user_inflation": float(nw_t["worst10_user_inflation"]),
                "short_job_inflation": float(nw_t["short_job_inflation"]),
                "long_job_inflation": float(nw_t["long_job_inflation"]),
                "hp_sla_violation_pct": float(nw_t["hp_sla_violation_pct"]),
            }
        )
        for pname in ("catboost_tweedie", "sla_fair_tweedie", "star_wait", "selective_hybrid_tweedie"):
            sub_t = df[(df["trace"] == tname) & (df["split"] == "test") & (df["policy"] == pname)]
            sub_v = df[(df["trace"] == tname) & (df["split"] == "val") & (df["policy"] == pname)]
            met = _evaluate_fairness_at_target(sub_t, sub_v, nw_t, 5.0)
            out_rows.append({"trace": tname, "policy": pname, **met})

    pd.DataFrame(out_rows).to_csv(RESULTS_DIR / "h_fairness_sla_summary.csv", index=False)
    print(f"[Module H DONE] Elapsed {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
