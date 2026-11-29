"""Module D: Cloud Billing Realism (Discrete 1/2/4/8-GPU VM Tiers & Cold-Start Boot Delay)."""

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
from core.paths import HELIOS_SPLITS_DIR, PROJECT_ROOT as ROOT, RESULTS_DIR  # noqa: E402
from core.sim_runner import align_predictions_by_id, build_jobs_from_df, run_hybrid_star_sim  # noqa: E402
from experiments.run_experiments import BASE_ALPHA_GRID, STAR_GRID, WARMUP_JOBS  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
_RAW_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _RAW_CACHE:
        _RAW_CACHE[tag] = pd.read_csv(path)
    return _RAW_CACHE[tag]


def _sim_worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    res = run_hybrid_star_sim(
        jobs=jobs,
        cluster_size=64,
        beta=float(task["beta"]),
        init_alpha=float(task["init_alpha"]),
        preempt_cloud_ratio=float(task["preempt_cloud_ratio"]),
        long_job_thres=float(task["long_job_thres"]),
        preempt_overhead_hr=float(task["ovh_base_min"]) / 60.0,
        preempt_overhead_per_gpu_hr=float(task["ovh_gpu_min"]) / 60.0,
        cost_gate_threshold=float(task["cost_gate"]),
        include_first_cloud_seg_on_retimeout=True,
        vm_discrete_rounding=bool(task["vm_discrete"]),
        cloud_boot_delay_hr=float(task["boot_min"]) / 60.0,
        symmetric_warmup_cohort=True,
        warmup_jobs=WARMUP_JOBS,
        gpus_per_node=8,
        cpus_per_node=48,
    )
    st = res["summary_stats"]
    return {
        **task["meta"],
        "factor": float(task["factor"]),
        "total_cloud_cost": float(st["total_cloud_cost"]),
        "avg_jct_hr": float(st["avg_jct"]),
        "p90_jct_hr": float(st["90_jct"]),
        "preempted_jobs": int(st["preempted_jobs"]),
        "cloud_jobs": int(st["cloud_jobs"]),
    }


def main() -> None:
    t_start = time.perf_counter()
    h_val_raw = pd.read_csv(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_raw = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    h_val_pred = pd.read_csv(RESULTS_DIR / "val_predictions.csv")
    h_test_pred = pd.read_csv(RESULTS_DIR / "test_predictions.csv")

    tw_val = align_predictions_by_id(h_val_raw, h_val_pred, "pred_catboost_tweedie_hr")
    hm_val = align_predictions_by_id(h_val_raw, h_val_pred, "pred_hist_mean_hr")
    tw_test = align_predictions_by_id(h_test_raw, h_test_pred, "pred_catboost_tweedie_hr")
    hm_test = align_predictions_by_id(h_test_raw, h_test_pred, "pred_hist_mean_hr")

    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    tw_ir = float(g2_proto["best_selective_cfg"]["tweedie"]["init_ratio"])
    tw_gate = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])
    hm_ir = float(g2_proto["best_selective_cfg"]["hist"]["init_ratio"])
    hm_gate = float(g2_proto["best_selective_cfg"]["hist"]["cost_gate_tau"])

    regimes = [
        ("continuous_0m", False, 0.0, 0.0, 0.0),
        ("discrete_vm_boot0m", True, 0.0, 0.0, 0.0),
        ("discrete_vm_boot2m", True, 2.0, 0.0, 0.0),
        ("discrete_vm_boot5m", True, 5.0, 0.0, 0.0),
        ("discrete_vm_boot2m_ovh2m1m", True, 2.0, 2.0, 1.0),
    ]

    tasks: List[Dict[str, Any]] = []
    h_val_path = str(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    h_test_path = str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")

    # Run baseline validation under continuous_0m so we can report zero-hindsight val-frozen policy alongside test envelopes
    for sp, tag, path, tw_a, hm_a, r_list in [
        ("val", "h_val", h_val_path, tw_val, hm_val, [regimes[0]]),
        ("test", "h_test", h_test_path, tw_test, hm_test, regimes),
    ]:
        for rname, vm_disc, boot_m, ob_m, og_m in r_list:
            meta_base = {"split": sp, "regime": rname, "vm_discrete": vm_disc, "boot_min": boot_m, "ovh_regime": f"{ob_m}+{og_m}"}
            tasks.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "ovh_base_min": ob_m, "ovh_gpu_min": og_m, "cost_gate": 0.0, "vm_discrete": vm_disc, "boot_min": boot_m, "factor": 0.0, "pred_arr": None, "meta": {**meta_base, "policy": "no_wait"}})
            for a in BASE_ALPHA_GRID:
                tasks.append({"df_tag": tag, "df_path": path, "beta": 0.0, "init_alpha": float(a * tw_scale), "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "ovh_base_min": ob_m, "ovh_gpu_min": og_m, "cost_gate": 0.0, "vm_discrete": vm_disc, "boot_min": boot_m, "factor": float(a * tw_scale), "pred_arr": tw_a, "meta": {**meta_base, "policy": "catboost_tweedie"}})
            for pname, parr, ir, gate in [
                ("star_wait", None, 0.0, 0.0),
                ("selective_hybrid_tweedie", tw_a, tw_ir, tw_gate),
                ("selective_hybrid_hist", hm_a, hm_ir, hm_gate),
            ]:
                for b in STAR_GRID:
                    tasks.append({"df_tag": tag, "df_path": path, "beta": float(b), "init_alpha": ir * float(b), "preempt_cloud_ratio": 3.0, "long_job_thres": 0.25, "ovh_base_min": ob_m, "ovh_gpu_min": og_m, "cost_gate": gate, "vm_discrete": vm_disc, "boot_min": boot_m, "factor": float(b), "pred_arr": parr, "meta": {**meta_base, "policy": pname}})

    print(f"[Module D] Running {len(tasks)} VM-tier & boot-delay sims across {MAX_WORKERS} workers...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        df = pd.DataFrame(list(pool.map(_sim_worker, tasks)))

    nw_cont_test = df[(df["split"] == "test") & (df["regime"] == "continuous_0m") & (df["policy"] == "no_wait")].iloc[0]
    c_cont0, j_cont0 = float(nw_cont_test["total_cloud_cost"]), float(nw_cont_test["avg_jct_hr"])

    nw_reg = df[df["policy"] == "no_wait"].set_index(["split", "regime"])
    for idx, r in df.iterrows():
        rc0 = float(nw_reg.loc[(r["split"], r["regime"]), "total_cloud_cost"])
        rj0 = float(nw_reg.loc[(r["split"], r["regime"]), "avg_jct_hr"])
        df.loc[idx, "reg_nw_cost"] = rc0
        df.loc[idx, "reg_nw_jct"] = rj0
        df.loc[idx, "cost_savings_pct"] = 100.0 * (rc0 - r["total_cloud_cost"]) / rc0
        df.loc[idx, "jct_increase_pct"] = 100.0 * (r["avg_jct_hr"] - rj0) / rj0
        df.loc[idx, "cost_ratio_vs_ideal_nw"] = r["total_cloud_cost"] / c_cont0
        df.loc[idx, "jct_increase_vs_ideal_nw_pct"] = 100.0 * (r["avg_jct_hr"] - j_cont0) / j_cont0
    df.to_csv(RESULTS_DIR / "d_cloud_vm_realism_full.csv", index=False)

    df_val = df[(df["split"] == "val") & (df["policy"] != "no_wait")]
    df_test = df[(df["split"] == "test") & (df["policy"] != "no_wait")]
    sum_rows = []
    for (rname, pname), sub in df_test.groupby(["regime", "policy"], as_index=False):
        ev2 = evaluate_envelope_under_cap(sub, 2.0)
        ev5 = evaluate_envelope_under_cap(sub, 5.0)
        val_sub = df_val[df_val["policy"] == pname]
        vf2 = evaluate_val_frozen_policy(val_sub, sub, 2.0)
        vf5 = evaluate_val_frozen_policy(val_sub, sub, 5.0)
        sum_rows.append(
            {
                "regime": rname,
                "policy": pname,
                "reg_nw_cost_inflation_pct": float(100.0 * (sub["reg_nw_cost"].iloc[0] - c_cont0) / c_cont0),
                "pareto_2pct": ev2["pareto_interp_pct"],
                "valfrozen_sav_2pct": vf2["test_valfrozen_sav_pct"],
                "valfrozen_jct_2pct": vf2["test_valfrozen_jct_pct"],
                "pareto_5pct": ev5["pareto_interp_pct"],
                "valfrozen_sav_5pct": vf5["test_valfrozen_sav_pct"],
                "valfrozen_jct_5pct": vf5["test_valfrozen_jct_pct"],
            }
        )
    pd.DataFrame(sum_rows).to_csv(RESULTS_DIR / "d_cloud_vm_realism_summary.csv", index=False)
    elapsed = time.perf_counter() - t_start
    (RESULTS_DIR / "d_cloud_vm_realism_protocol.json").write_text(
        json.dumps({"elapsed_sec": elapsed, "n_sims": len(tasks)}, indent=2), encoding="utf-8"
    )
    print(f"[Module D DONE] Elapsed {elapsed:.1f}s")


if __name__ == "__main__":
    main()
