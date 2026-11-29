"""Module B: Strictly Causal Online PI Budget-Tracking Controller (Unified Engine, Pre-Test Validated)."""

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

from core.eval_utils import evaluate_val_frozen_policy  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR, PROJECT_ROOT as ROOT, RESULTS_DIR  # noqa: E402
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
PI_CANDIDATES = [
    (2.0, 0.25, 150),
    (4.0, 0.50, 150),
    (2.0, 0.25, 250),
    (4.0, 0.50, 250),
]

_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def _make_nonstationary_df(df: pd.DataFrame) -> pd.DataFrame:
    """Stretch inter-arrival gaps by 1.35x in outer 30% ends and compress to 0.55x in middle 40% burst."""
    out = df.copy()
    sub_dt = pd.to_datetime(out["submit_time"])
    rel_sec = (sub_dt - sub_dt.min()).dt.total_seconds().to_numpy(dtype=np.float64)
    gaps = np.diff(rel_sec, prepend=rel_sec[0])
    n = len(out)
    scaled_gaps = gaps.copy()
    for i in range(1, n):
        frac = i / n
        mult = 0.55 if (0.30 <= frac <= 0.70) else 1.35
        scaled_gaps[i] = gaps[i] * mult
    new_rel_sec = np.cumsum(scaled_gaps)
    t0 = sub_dt.min()
    out["submit_time"] = [t0 + pd.Timedelta(seconds=float(s)) for s in new_rel_sec]
    return out


def _worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    csize = int(task["cluster_size"])
    kind = str(task["kind"])

    # Use unified run_hybrid_star_sim & run_adaptive_compute_wait_sim for ALL policies (symmetric cohort + shared ledger)
    if kind == "no_wait":
        res = run_hybrid_star_sim(
            jobs, cluster_size=csize, beta=0.0, init_alpha=0.0, preempt_cloud_ratio=-1.0, long_job_thres=-1.0,
            include_first_cloud_seg_on_retimeout=True, symmetric_warmup_cohort=True, warmup_jobs=WARMUP_JOBS,
        )
        trace = []
    elif kind == "static_tweedie":
        f = float(task["factor"])
        res = run_hybrid_star_sim(
            jobs, cluster_size=csize, beta=0.0, init_alpha=f, preempt_cloud_ratio=-1.0, long_job_thres=-1.0,
            cost_gate_threshold=0.0, include_first_cloud_seg_on_retimeout=True, symmetric_warmup_cohort=True, warmup_jobs=WARMUP_JOBS,
        )
        trace = []
    elif kind == "static_star":
        b = float(task["factor"])
        res = run_hybrid_star_sim(
            jobs, cluster_size=csize, beta=b, init_alpha=0.0, preempt_cloud_ratio=3.0, long_job_thres=0.25,
            cost_gate_threshold=0.0, include_first_cloud_seg_on_retimeout=True, symmetric_warmup_cohort=True, warmup_jobs=WARMUP_JOBS,
        )
        trace = []
    elif kind == "static_sel_tw":
        b = float(task["factor"])
        res = run_hybrid_star_sim(
            jobs, cluster_size=csize, beta=b, init_alpha=float(task["init_ratio"]) * b, preempt_cloud_ratio=3.0,
            long_job_thres=0.25, cost_gate_threshold=float(task["gate"]),
            include_first_cloud_seg_on_retimeout=True, symmetric_warmup_cohort=True, warmup_jobs=WARMUP_JOBS,
        )
        trace = []
    else:
        res = run_adaptive_compute_wait_sim(
            jobs,
            cluster_size=csize,
            target_jct_inc=float(task["target_jct_inc"]),
            init_alpha=float(task["init_alpha"]),
            kp=float(task["kp"]),
            ki=float(task["ki"]),
            window_jobs=int(task["window_jobs"]),
            mode=str(task["pi_mode"]),
            init_ratio=float(task.get("init_ratio", 0.25)),
            cost_gate_threshold=float(task.get("gate", 0.0)),
            preempt_cloud_ratio=3.0 if task["pi_mode"] == "selective_hybrid" else -1.0,
            long_job_thres=0.25,
            include_first_cloud_seg_on_retimeout=True,
            symmetric_warmup_cohort=True,
            warmup_jobs=WARMUP_JOBS,
        )
        trace = res.get("controller_trace", [])

    st = res["summary_stats"]
    out = dict(task["meta"])
    out.update(
        {
            "cluster_size": csize,
            "factor": float(task.get("factor", 0.0)),
            "total_cloud_cost": float(st["total_cloud_cost"]),
            "avg_jct_hr": float(st["avg_jct"]),
            "p90_jct_hr": float(st["90_jct"]),
            "preempted_jobs": int(st["preempted_jobs"]),
            "cluster_utilization": float(st["cluster_utilization"]),
        }
    )
    if task.get("return_trace"):
        out["controller_trace"] = trace
    return out


def _select_static_val_factors(
    pool: ProcessPoolExecutor,
    val_tag: str,
    val_path: str,
    csize: int,
    val_pred: np.ndarray,
    tw_scale: float,
    ir: float,
    gate: float,
) -> Dict[str, Dict[float, float]]:
    """Select static factors strictly on PRE-TEST validation data for both +2% and +5% JCT targets."""
    tasks = [{"df_tag": val_tag, "df_path": val_path, "kind": "no_wait", "cluster_size": csize, "meta": {"policy": "no_wait"}}]
    for a in BASE_ALPHA_GRID:
        tasks.append({"df_tag": val_tag, "df_path": val_path, "kind": "static_tweedie", "cluster_size": csize, "factor": float(a * tw_scale), "pred_arr": val_pred, "meta": {"policy": "static_tweedie"}})
    for b in STAR_GRID:
        tasks.append({"df_tag": val_tag, "df_path": val_path, "kind": "static_star", "cluster_size": csize, "factor": float(b), "meta": {"policy": "static_star"}})
        tasks.append({"df_tag": val_tag, "df_path": val_path, "kind": "static_sel_tw", "cluster_size": csize, "factor": float(b), "init_ratio": ir, "gate": gate, "pred_arr": val_pred, "meta": {"policy": "static_sel_tw"}})

    df_v = pd.DataFrame(list(pool.map(_worker, tasks)))
    nw = df_v[df_v["policy"] == "no_wait"].iloc[0]
    df_v["cost_savings_pct"] = 100.0 * (nw["total_cloud_cost"] - df_v["total_cloud_cost"]) / nw["total_cloud_cost"]
    df_v["jct_increase_pct"] = 100.0 * (df_v["avg_jct_hr"] - nw["avg_jct_hr"]) / nw["avg_jct_hr"]

    out: Dict[str, Dict[float, float]] = {}
    for pol in ("static_tweedie", "static_star", "static_sel_tw"):
        sub = df_v[df_v["policy"] == pol]
        out[pol] = {
            2.0: evaluate_val_frozen_policy(sub, sub, 2.0)["val_selected_factor"],
            5.0: evaluate_val_frozen_policy(sub, sub, 5.0)["val_selected_factor"],
        }
    return out


def main() -> None:
    t_start = time.perf_counter()
    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale_h = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    ph_proto = json.loads((RESULTS_DIR / "philly_protocol.json").read_text(encoding="utf-8"))

    tw_ir_h = float(g2_proto["best_selective_cfg"]["tweedie"]["init_ratio"])
    tw_gate_h = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])
    tw_ir_p = float(ph_proto["best_selective_cfg"]["catboost_tweedie"]["init_ratio"])
    tw_gate_p = float(ph_proto["best_selective_cfg"]["catboost_tweedie"]["tau"])

    h_val_raw = pd.read_csv(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_raw = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    h_val_pred = align_predictions_by_id(h_val_raw, pd.read_csv(RESULTS_DIR / "val_predictions.csv"), "pred_catboost_tweedie_hr")
    h_test_pred = align_predictions_by_id(h_test_raw, pd.read_csv(RESULTS_DIR / "test_predictions.csv"), "pred_catboost_tweedie_hr")

    p_val_raw = pd.read_csv(RESULTS_DIR / "philly_val_raw.csv")
    p_test_raw = pd.read_csv(RESULTS_DIR / "philly_test_raw.csv")
    p_val_pred = align_predictions_by_id(p_val_raw, pd.read_csv(RESULTS_DIR / "philly_val_predictions.csv"), "pred_catboost_tweedie_hr")
    p_test_pred = align_predictions_by_id(p_test_raw, pd.read_csv(RESULTS_DIR / "philly_test_predictions.csv"), "pred_catboost_tweedie_hr")

    h_val_path = str(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_path = str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    p_val_path = str(RESULTS_DIR / "philly_val_raw.csv")
    p_test_path = str(RESULTS_DIR / "philly_test_raw.csv")

    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        # Step B0: Strictly pre-test validation calibration on Helios 64n and Philly 36n for +2% and +5%
        print("[B0] Calibrating ALL static & initial factors strictly on Validation (Helios 64n & Philly 36n)...")
        h_static_f = _select_static_val_factors(pool, "h_val", h_val_path, 64, h_val_pred, tw_scale_h, tw_ir_h, tw_gate_h)
        p_static_f = _select_static_val_factors(pool, "p_val", p_val_path, 36, p_val_pred, 1.0, tw_ir_p, tw_gate_p)
        print("[B0] Helios val factors:", h_static_f)
        print("[B0] Philly val factors:", p_static_f)

        # Step B1: Tune PI parameters on Helios Validation across {48, 64, 80} nodes targeting 2% and 5%
        print("[B1] Tuning PI (kp, ki, window) on Helios Validation...")
        val_tasks: List[Dict[str, Any]] = []
        for cs in (48, 64, 80):
            val_tasks.append({"df_tag": "h_val", "df_path": h_val_path, "kind": "no_wait", "cluster_size": cs, "meta": {"policy": "no_wait", "kp": 0, "ki": 0, "win": 0, "target_pct": 0}})
            for tgt in (2.0, 5.0):
                for kp, ki, win in PI_CANDIDATES:
                    val_tasks.append(
                        {
                            "df_tag": "h_val",
                            "df_path": h_val_path,
                            "kind": "adaptive",
                            "pi_mode": "compute_wait",
                            "cluster_size": cs,
                            "target_jct_inc": tgt / 100.0,
                            "init_alpha": h_static_f["static_tweedie"][tgt],
                            "kp": kp,
                            "ki": ki,
                            "window_jobs": win,
                            "pred_arr": h_val_pred,
                            "meta": {"policy": "adaptive_pi_tweedie", "kp": kp, "ki": ki, "win": win, "target_pct": tgt},
                        }
                    )
        val_df = pd.DataFrame(list(pool.map(_worker, val_tasks)))
        nw_val = val_df[val_df["policy"] == "no_wait"].set_index("cluster_size")
        val_df["cost_savings_pct"] = 100.0 * (val_df["cluster_size"].map(nw_val["total_cloud_cost"]) - val_df["total_cloud_cost"]) / val_df["cluster_size"].map(nw_val["total_cloud_cost"])
        val_df["jct_increase_pct"] = 100.0 * (val_df["avg_jct_hr"] - val_df["cluster_size"].map(nw_val["avg_jct_hr"])) / val_df["cluster_size"].map(nw_val["avg_jct_hr"])
        val_df["abs_err_pct"] = (val_df["jct_increase_pct"] - val_df["target_pct"]).abs()
        val_df.to_csv(RESULTS_DIR / "b_adaptive_val_tuning.csv", index=False)

        ad_val = val_df[val_df["policy"] == "adaptive_pi_tweedie"]
        best_pi_row = ad_val.groupby(["kp", "ki", "win"], as_index=False)["abs_err_pct"].mean().sort_values("abs_err_pct").iloc[0]
        best_kp, best_ki, best_win = float(best_pi_row["kp"]), float(best_pi_row["ki"]), int(best_pi_row["win"])
        print(f"[B1] Selected PI: kp={best_kp}, ki={best_ki}, window={best_win} (mean |err|={best_pi_row['abs_err_pct']:.2f}%)")

        # Step B2: Evaluate Static vs Adaptive across Helios 32-96n, Philly 28-44n, & Non-Stationary Load (ALL unified loop)
        test_tasks: List[Dict[str, Any]] = []
        for tname, tag, path, nodes, pred, sf, ir, gate in [
            ("helios", "h_test", h_test_path, HELIOS_NODES, h_test_pred, h_static_f, tw_ir_h, tw_gate_h),
            ("philly", "p_test", p_test_path, PHILLY_NODES, p_test_pred, p_static_f, tw_ir_p, tw_gate_p),
        ]:
            for cs in nodes:
                test_tasks.append({"df_tag": tag, "df_path": path, "kind": "no_wait", "cluster_size": cs, "meta": {"trace": tname, "policy": "no_wait", "target_pct": 0.0}})
                for tgt in (2.0, 5.0):
                    test_tasks.append({"df_tag": tag, "df_path": path, "kind": "static_tweedie", "cluster_size": cs, "factor": sf["static_tweedie"][tgt], "pred_arr": pred, "meta": {"trace": tname, "policy": f"static_tweedie_{int(tgt)}pct", "target_pct": tgt}})
                    test_tasks.append({"df_tag": tag, "df_path": path, "kind": "static_star", "cluster_size": cs, "factor": sf["static_star"][tgt], "meta": {"trace": tname, "policy": f"static_star_wait_{int(tgt)}pct", "target_pct": tgt}})
                    test_tasks.append({"df_tag": tag, "df_path": path, "kind": "static_sel_tw", "cluster_size": cs, "factor": sf["static_sel_tw"][tgt], "init_ratio": ir, "gate": gate, "pred_arr": pred, "meta": {"trace": tname, "policy": f"static_sel_tw_{int(tgt)}pct", "target_pct": tgt}})
                    test_tasks.append(
                        {
                            "df_tag": tag,
                            "df_path": path,
                            "kind": "adaptive",
                            "pi_mode": "compute_wait",
                            "cluster_size": cs,
                            "target_jct_inc": tgt / 100.0,
                            "init_alpha": sf["static_tweedie"][tgt],
                            "kp": best_kp,
                            "ki": best_ki,
                            "window_jobs": best_win,
                            "pred_arr": pred,
                            "return_trace": (tname == "helios" and cs in (32, 64) and tgt == 5.0),
                            "meta": {"trace": tname, "policy": f"adaptive_pi_tweedie_{int(tgt)}pct", "target_pct": tgt},
                        }
                    )
                    test_tasks.append(
                        {
                            "df_tag": tag,
                            "df_path": path,
                            "kind": "adaptive",
                            "pi_mode": "selective_hybrid",
                            "cluster_size": cs,
                            "target_jct_inc": tgt / 100.0,
                            "init_alpha": sf["static_sel_tw"][tgt],
                            "kp": best_kp,
                            "ki": best_ki,
                            "window_jobs": best_win,
                            "init_ratio": ir,
                            "gate": gate,
                            "pred_arr": pred,
                            "meta": {"trace": tname, "policy": f"adaptive_pi_sel_tw_{int(tgt)}pct", "target_pct": tgt},
                        }
                    )

        # Non-stationary load shift on Helios Test (64n), including static_sel_tw_5pct control
        ns_df = _make_nonstationary_df(h_test_raw)
        ns_path = RESULTS_DIR / "b_helios_nonstationary_test.csv"
        ns_df.to_csv(ns_path, index=False)
        for kind, pol, kw in [
            ("no_wait", "no_wait", {"meta": {"trace": "helios_nonstationary", "policy": "no_wait", "target_pct": 0.0}}),
            ("static_tweedie", "static_tweedie_5pct", {"factor": h_static_f["static_tweedie"][5.0], "pred_arr": h_test_pred, "meta": {"trace": "helios_nonstationary", "policy": "static_tweedie_5pct", "target_pct": 5.0}}),
            ("static_star", "static_star_wait_5pct", {"factor": h_static_f["static_star"][5.0], "meta": {"trace": "helios_nonstationary", "policy": "static_star_wait_5pct", "target_pct": 5.0}}),
            ("static_sel_tw", "static_sel_tw_5pct", {"factor": h_static_f["static_sel_tw"][5.0], "init_ratio": tw_ir_h, "gate": tw_gate_h, "pred_arr": h_test_pred, "meta": {"trace": "helios_nonstationary", "policy": "static_sel_tw_5pct", "target_pct": 5.0}}),
            ("adaptive", "adaptive_pi_tweedie_5pct", {"pi_mode": "compute_wait", "target_jct_inc": 0.05, "init_alpha": h_static_f["static_tweedie"][5.0], "kp": best_kp, "ki": best_ki, "window_jobs": best_win, "pred_arr": h_test_pred, "return_trace": True, "meta": {"trace": "helios_nonstationary", "policy": "adaptive_pi_tweedie_5pct", "target_pct": 5.0}}),
            ("adaptive", "adaptive_pi_sel_tw_5pct", {"pi_mode": "selective_hybrid", "target_jct_inc": 0.05, "init_alpha": h_static_f["static_sel_tw"][5.0], "kp": best_kp, "ki": best_ki, "window_jobs": best_win, "init_ratio": tw_ir_h, "gate": tw_gate_h, "pred_arr": h_test_pred, "meta": {"trace": "helios_nonstationary", "policy": "adaptive_pi_sel_tw_5pct", "target_pct": 5.0}}),
        ]:
            t_item = {"df_tag": "h_ns", "df_path": str(ns_path), "kind": kind, "cluster_size": 64}
            t_item.update(kw)
            test_tasks.append(t_item)

        print(f"[B2] Running {len(test_tasks)} unified static vs adaptive simulations across {MAX_WORKERS} workers...")
        results = list(pool.map(_worker, test_tasks))

    trace_rows = []
    for r in results:
        if "controller_trace" in r:
            tr = r.pop("controller_trace")
            for pt in tr:
                trace_rows.append({"trace": r["trace"], "cluster_size": r["cluster_size"], "policy": r["policy"], **pt})

    res_df = pd.DataFrame(results)
    nw = res_df[res_df["policy"] == "no_wait"].set_index(["trace", "cluster_size"])
    for idx, r in res_df.iterrows():
        c0 = float(nw.loc[(r["trace"], r["cluster_size"]), "total_cloud_cost"])
        j0 = float(nw.loc[(r["trace"], r["cluster_size"]), "avg_jct_hr"])
        j_inc = 100.0 * (r["avg_jct_hr"] - j0) / j0
        res_df.loc[idx, "cost_savings_pct"] = 100.0 * (c0 - r["total_cloud_cost"]) / c0
        res_df.loc[idx, "jct_increase_pct"] = j_inc
        res_df.loc[idx, "cap_overshoot_pp"] = j_inc - float(r["target_pct"])

    res_df.to_csv(RESULTS_DIR / "b_adaptive_load_sweep.csv", index=False)
    pd.DataFrame(trace_rows).to_csv(RESULTS_DIR / "b_adaptive_trajectory_64n_32n.csv", index=False)
    elapsed = time.perf_counter() - t_start
    (RESULTS_DIR / "b_adaptive_protocol.json").write_text(
        json.dumps(
            {
                "elapsed_sec": elapsed,
                "best_kp": best_kp,
                "best_ki": best_ki,
                "best_win": best_win,
                "helios_val_static_factors": h_static_f,
                "philly_val_static_factors": p_static_f,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[Module B DONE] Elapsed {elapsed:.1f}s")


if __name__ == "__main__":
    main()
