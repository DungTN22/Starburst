"""Module F: Finite Cloud GPU Quotas, Dynamic Spot Pricing, Spot Revocations & Egress."""

from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.eval_utils import evaluate_envelope_under_cap, evaluate_val_frozen_policy  # noqa: E402
from core.paths import HELIOS_SPLITS_DIR, RESULTS_DIR  # noqa: E402
from core.realism_sim import default_diurnal_spot_price, run_realistic_starburst_sim  # noqa: E402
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
        cluster_size=64,
        beta=float(task["beta"]),
        init_alpha=float(task["init_alpha"]),
        preempt_cloud_ratio=float(task["preempt_cloud_ratio"]),
        long_job_thres=float(task["long_job_thres"]),
        cost_gate_threshold=float(task.get("cost_gate", 0.0)),
        include_first_cloud_seg_on_retimeout=True,
        cloud_boot_delay_hr=float(task.get("boot_min", 0.0)) / 60.0,
        max_cloud_gpus=int(task.get("max_cloud_gpus", 0)),
        price_fn=default_diurnal_spot_price if task.get("dyn_price", False) else None,
        price_aware_beta=float(task.get("price_beta", 0.0)),
        spot_revocation_rate_per_hr=float(task.get("spot_rev_rate", 0.0)),
        egress_cost_per_gb=float(task.get("egress_per_gb", 0.0)),
        base_data_gb=float(task.get("base_data_gb", 0.0)),
        data_gb_per_gpu_hr=float(task.get("data_gb_per_gpu_hr", 0.0)),
        symmetric_warmup_cohort=True,
        warmup_jobs=WARMUP_JOBS,
    )
    st = res["summary_stats"]
    return {
        **task["meta"],
        "factor": float(task["factor"]),
        "total_cloud_cost": float(st.get("total_market_cost", st["total_cloud_cost"])) if task.get("use_market_cost") else float(st["total_cloud_cost"]),
        "avg_jct_hr": float(st.get("avg_real_jct", st["avg_jct"])) if task.get("use_market_cost") else float(st["avg_jct"]),
        "mean_quota_wait_min": float(st.get("mean_quota_wait_min", 0.0)),
        "cloud_stockouts": int(st.get("cloud_stockouts", 0)),
        "spot_revocations": int(st.get("spot_revocations", 0)),
        "egress_cost": float(st.get("egress_cost", 0.0)),
    }


def main() -> None:
    t0 = time.perf_counter()
    h_val_raw = pd.read_csv(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_raw = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    tw_val = align_predictions_by_id(h_val_raw, pd.read_csv(RESULTS_DIR / "val_predictions.csv"), "pred_catboost_tweedie_hr")
    tw_test = align_predictions_by_id(h_test_raw, pd.read_csv(RESULTS_DIR / "test_predictions.csv"), "pred_catboost_tweedie_hr")

    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    tw_ir = float(g2_proto["best_selective_cfg"]["tweedie"]["init_ratio"])
    tw_gate = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])

    # Regimes: baseline unlimited fixed -> quota 512/256/128 -> dynamic spot + egress -> spot revocations
    regimes = [
        ("unlim_fixed", 0, False, 0.0, 0.0, 0.0, 0.0, 0.0),
        ("quota_512", 512, False, 0.0, 0.0, 0.0, 0.0, 0.0),
        ("quota_256", 256, False, 0.0, 0.0, 0.0, 0.0, 0.0),
        ("quota_128", 128, False, 0.0, 0.0, 0.0, 0.0, 0.0),
        ("spot_dyn_egress", 256, True, 0.0, 0.09, 2.0, 1.5, 2.0),
        ("spot_rev5pct_egress", 256, True, 0.05, 0.09, 2.0, 1.5, 2.0),
    ]

    h_val_path = str(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_path = str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    tasks: List[Dict[str, Any]] = []

    val_regimes = [regimes[0], ("spot_dyn_egress", 256, True, 0.0, 0.09, 2.0, 1.5, 2.0)]
    for sp, tag, path, a_tw, rlist in [("val", "h_val", h_val_path, tw_val, val_regimes), ("test", "h_test", h_test_path, tw_test, regimes)]:
        for rname, qcap, dyn_p, srev, egr, bdata, dpg, boot_m in rlist:
            kw_r = {"max_cloud_gpus": qcap, "dyn_price": dyn_p, "spot_rev_rate": srev, "egress_per_gb": egr, "base_data_gb": bdata, "data_gb_per_gpu_hr": dpg, "boot_min": boot_m, "use_market_cost": True}
            mbase = {"split": sp, "regime": rname, "quota_gpus": qcap}
            tasks.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "factor": 0.0, **kw_r, "meta": {**mbase, "policy": "no_wait"}})
            if sp == "test" or rname == "unlim_fixed":
                for a in BASE_ALPHA_GRID:
                    tasks.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": float(a * tw_scale), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "factor": float(a * tw_scale), "pred_arr": a_tw, **kw_r, "meta": {**mbase, "policy": "catboost_tweedie"}})
                    if dyn_p:
                        tasks.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": float(a * tw_scale), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "price_beta": 1.2, "factor": float(a * tw_scale), "pred_arr": a_tw, **kw_r, "meta": {**mbase, "policy": "price_aware_tweedie"}})
                if rname == "unlim_fixed":
                    for b in STAR_GRID:
                        tasks.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": 0.0, "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": 0.0, "factor": float(b), **kw_r, "meta": {**mbase, "policy": "star_wait"}})
                        tasks.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": tw_ir * float(b), "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": tw_gate, "factor": float(b), "pred_arr": a_tw, **kw_r, "meta": {**mbase, "policy": "selective_hybrid_tweedie"}})
                elif sp == "test":
                    for b in STAR_GRID:
                        tasks.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": 0.0, "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": 0.0, "factor": float(b), **kw_r, "meta": {**mbase, "policy": "star_wait"}})
                        tasks.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": tw_ir * float(b), "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "cost_gate": tw_gate, "factor": float(b), "pred_arr": a_tw, **kw_r, "meta": {**mbase, "policy": "selective_hybrid_tweedie"}})
            else:
                # Val sweep specifically for price_aware_tweedie under dynamic pricing
                for a in BASE_ALPHA_GRID:
                    tasks.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": float(a * tw_scale), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "price_beta": 1.2, "factor": float(a * tw_scale), "pred_arr": a_tw, **kw_r, "meta": {**mbase, "policy": "price_aware_tweedie"}})

    print(f"[Module F] Running {len(tasks)} cloud market sims across {MAX_WORKERS} workers...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        df = pd.DataFrame(list(pool.map(_worker, tasks)))

    nw = df[df["policy"] == "no_wait"].set_index(["split", "regime"])
    for idx, r in df.iterrows():
        rc0 = float(nw.loc[(r["split"], r["regime"]), "total_cloud_cost"])
        rj0 = float(nw.loc[(r["split"], r["regime"]), "avg_jct_hr"])
        df.loc[idx, "cost_savings_pct"] = 100.0 * (rc0 - r["total_cloud_cost"]) / rc0
        df.loc[idx, "jct_increase_pct"] = 100.0 * (r["avg_jct_hr"] - rj0) / rj0

    df_val = df[(df["split"] == "val") & (df["policy"] != "no_wait")]
    df_test = df[(df["split"] == "test") & (df["policy"] != "no_wait")]
    sum_rows = []
    for (rname, pname), sub in df_test.groupby(["regime", "policy"], as_index=False):
        vreg = "spot_dyn_egress" if pname == "price_aware_tweedie" else "unlim_fixed"
        sub_v = df_val[(df_val["policy"] == pname) & (df_val["regime"] == vreg)]
        ev2 = evaluate_envelope_under_cap(sub, 2.0)
        ev5 = evaluate_envelope_under_cap(sub, 5.0)
        vf2 = evaluate_val_frozen_policy(sub_v, sub, 2.0)
        vf5 = evaluate_val_frozen_policy(sub_v, sub, 5.0)
        sum_rows.append(
            {
                "regime": rname,
                "policy": pname,
                "quota_gpus": int(sub["quota_gpus"].iloc[0]),
                "pareto_2pct": ev2["pareto_interp_pct"],
                "pareto_5pct": ev5["pareto_interp_pct"],
                "valfrozen_2pct": vf2["test_valfrozen_sav_pct"],
                "valfrozen_5pct": vf5["test_valfrozen_sav_pct"],
                "mean_quota_wait_min": float(sub["mean_quota_wait_min"].mean()),
                "stockouts": int(sub["cloud_stockouts"].max()),
                "spot_revocations": int(sub["spot_revocations"].max()),
            }
        )
    pd.DataFrame(sum_rows).to_csv(RESULTS_DIR / "f_cloud_market_summary.csv", index=False)
    print(f"[Module F DONE] Elapsed {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
