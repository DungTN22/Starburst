"""Module J: Formal Evaluation of 100% Causal Pull-on-Free Cloud-to-Local Migration
across Helios Venus (64 nodes) and Microsoft Philly (36 nodes), including validation-frozen
parameter selection, ideal vs realistic VM/boot/overhead friction, and correlated non-preemptible jobs.
"""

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
from core.sim_runner import align_predictions_by_id, build_jobs_from_df  # noqa: E402
from experiments.run_experiments import WARMUP_JOBS  # noqa: E402
from experiments.run_pull_migration_proto import run_pull_on_free_sim  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
_DF_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _DF_CACHE:
        _DF_CACHE[tag] = pd.read_csv(path)
    return _DF_CACHE[tag]


def _worker(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=task.get("pred_arr"))
    res = run_pull_on_free_sim(
        jobs=jobs,
        cluster_size=int(task["cluster_size"]),
        init_alpha=float(task["init_alpha"]),
        cost_gate_threshold=float(task.get("cost_gate", 0.0)),
        min_cloud_age_hr=float(task["min_age_hr"]),
        pull_priority=str(task["pull_prio"]),
        preempt_overhead_hr=float(task.get("ovh_base_hr", 0.0)),
        preempt_overhead_per_gpu_hr=float(task.get("ovh_gpu_hr", 0.0)),
        cloud_boot_delay_hr=float(task.get("boot_hr", 0.0)),
        vm_discrete_rounding=bool(task.get("vm_round", False)),
        non_preemptible_mask=task.get("np_mask"),
        warmup_jobs=WARMUP_JOBS,
    )
    return {**task["meta"], "factor": float(task["factor"]), **res}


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

    h_val_raw = pd.read_csv(h_val_path)
    h_test_raw = pd.read_csv(h_test_path)
    p_val_raw = pd.read_csv(p_val_path)
    p_test_raw = pd.read_csv(p_test_path)

    h_tw_v = align_predictions_by_id(h_val_raw, pd.read_csv(RESULTS_DIR / "val_predictions.csv"), "pred_catboost_tweedie_hr")
    h_tw_t = align_predictions_by_id(h_test_raw, pd.read_csv(RESULTS_DIR / "test_predictions.csv"), "pred_catboost_tweedie_hr")
    p_tw_v = align_predictions_by_id(p_val_raw, pd.read_csv(RESULTS_DIR / "philly_val_predictions.csv"), "pred_catboost_tweedie_hr")
    p_tw_t = align_predictions_by_id(p_test_raw, pd.read_csv(RESULTS_DIR / "philly_test_predictions.csv"), "pred_catboost_tweedie_hr")

    rng_m = np.random.default_rng(42)
    h_corr_np = (h_test_raw["gpu_num"].to_numpy() >= 4) | (h_test_raw["node_num"].to_numpy() > 1) | ((h_test_raw["gpu_num"].to_numpy() == 2) & (rng_m.random(len(h_test_raw)) < 0.45))

    alpha_grid = [0.0, 0.001, 0.003, 0.01, 0.02, 0.04, 0.08, 0.16, 0.32, 0.64, 1.28]
    tasks: List[Dict[str, Any]] = []

    # 1. Helios 64n: val (ideal + vm_boot2m_ovh2m1m) & test (ideal + vm_boot2m_ovh2m1m + corr34)
    h_regimes_val = [
        ("ideal", 0.0, 0.0, 0.0, False, None),
        ("vm_boot2m_ovh2m1m", 2.0 / 60.0, 1.0 / 60.0, 2.0 / 60.0, True, None),
    ]
    h_regimes_test = h_regimes_val + [
        ("corr34_boot2m_ovh2m1m", 2.0 / 60.0, 1.0 / 60.0, 2.0 / 60.0, True, h_corr_np),
    ]
    for sp, tag, path, pred, rlist in [
        ("val", "h_val", str(h_val_path), h_tw_v, h_regimes_val),
        ("test", "h_test", str(h_test_path), h_tw_t, h_regimes_test),
    ]:
        for rname, ovh_b, ovh_g, boot_h, vm_r, npm in rlist:
            kw = {"cluster_size": 64, "ovh_base_hr": ovh_b, "ovh_gpu_hr": ovh_g, "boot_hr": boot_h, "vm_round": vm_r, "np_mask": npm}
            mbase = {"trace": "helios", "split": sp, "regime": rname}
            tasks.append({"df_tag": tag, "df_path": path, "init_alpha": 0.0, "min_age_hr": 1e9, "pull_prio": "gpu", "factor": 0.0, **kw, "meta": {**mbase, "policy": "no_wait"}})
            tasks.append({"df_tag": tag, "df_path": path, "init_alpha": 0.0, "min_age_hr": 0.25, "pull_prio": "gpu", "factor": 0.25, **kw, "meta": {**mbase, "policy": "pull_note_15m"}})
            for a in alpha_grid:
                tasks.append({"df_tag": tag, "df_path": path, "init_alpha": float(a * tw_scale_h), "cost_gate": tw_gate_h, "min_age_hr": 0.25, "pull_prio": "pred_rem_cost", "factor": float(a * tw_scale_h), "pred_arr": pred, **kw, "meta": {**mbase, "policy": "pull_tweedie_15m"}})

    # 2. Philly 36n: val & test (ideal + vm_boot2m_ovh2m1m)
    p_regimes = [
        ("ideal", 0.0, 0.0, 0.0, False, None),
        ("vm_boot2m_ovh2m1m", 2.0 / 60.0, 1.0 / 60.0, 2.0 / 60.0, True, None),
    ]
    for sp, tag, path, pred in [
        ("val", "p_val", str(p_val_path), p_tw_v),
        ("test", "p_test", str(p_test_path), p_tw_t),
    ]:
        for rname, ovh_b, ovh_g, boot_h, vm_r, npm in p_regimes:
            kw = {"cluster_size": 36, "ovh_base_hr": ovh_b, "ovh_gpu_hr": ovh_g, "boot_hr": boot_h, "vm_round": vm_r, "np_mask": npm}
            mbase = {"trace": "philly", "split": sp, "regime": rname}
            tasks.append({"df_tag": tag, "df_path": path, "init_alpha": 0.0, "min_age_hr": 1e9, "pull_prio": "gpu", "factor": 0.0, **kw, "meta": {**mbase, "policy": "no_wait"}})
            tasks.append({"df_tag": tag, "df_path": path, "init_alpha": 0.0, "min_age_hr": 0.25, "pull_prio": "gpu", "factor": 0.25, **kw, "meta": {**mbase, "policy": "pull_note_15m"}})
            for a in alpha_grid:
                tasks.append({"df_tag": tag, "df_path": path, "init_alpha": float(a), "cost_gate": tw_gate_p, "min_age_hr": 0.25, "pull_prio": "pred_rem_cost", "factor": float(a), "pred_arr": pred, **kw, "meta": {**mbase, "policy": "pull_tweedie_15m"}})

    print(f"[Module J] Running {len(tasks)} Pull-on-Free sims across {MAX_WORKERS} workers...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        df = pd.DataFrame(list(pool.map(_worker, tasks)))

    nw = df[df["policy"] == "no_wait"].set_index(["trace", "split", "regime"])
    for idx, r in df.iterrows():
        rc0 = float(nw.loc[(r["trace"], r["split"], r["regime"]), "total_cloud_cost"])
        rj0 = float(nw.loc[(r["trace"], r["split"], r["regime"]), "avg_jct_hr"])
        df.loc[idx, "cost_savings_pct"] = 100.0 * (rc0 - r["total_cloud_cost"]) / rc0
        df.loc[idx, "jct_increase_pct"] = 100.0 * (r["avg_jct_hr"] - rj0) / rj0

    df.to_csv(RESULTS_DIR / "j_pull_migration_full.csv", index=False)

    # Summarize test results + val-frozen selection
    sum_rows = []
    df_val = df[(df["split"] == "val") & (df["policy"] != "no_wait")]
    df_test = df[(df["split"] == "test") & (df["policy"] != "no_wait")]
    for (tr, rg, pol), sub_t in df_test.groupby(["trace", "regime", "policy"], as_index=False):
        vreg = "vm_boot2m_ovh2m1m" if "boot2m" in rg else "ideal"
        sub_v = df_val[(df_val["trace"] == tr) & (df_val["regime"] == vreg) & (df_val["policy"] == pol)]
        ev05 = evaluate_envelope_under_cap(sub_t, 0.5)["pareto_interp_pct"]
        ev2 = evaluate_envelope_under_cap(sub_t, 2.0)["pareto_interp_pct"]
        ev5 = evaluate_envelope_under_cap(sub_t, 5.0)["pareto_interp_pct"]
        vf2 = evaluate_val_frozen_policy(sub_v, sub_t, 2.0) if not sub_v.empty else {"test_valfrozen_sav_pct": np.nan, "test_valfrozen_jct_pct": np.nan}
        vf5 = evaluate_val_frozen_policy(sub_v, sub_t, 5.0) if not sub_v.empty else {"test_valfrozen_sav_pct": np.nan, "test_valfrozen_jct_pct": np.nan}
        s0 = sub_t[sub_t["jct_increase_pct"] <= 0.15]["cost_savings_pct"].max()
        sum_rows.append(
            {
                "trace": tr,
                "regime": rg,
                "policy": pol,
                "sav_at_0pct_jct": float(s0) if pd.notna(s0) else np.nan,
                "pareto_05pct": ev05,
                "pareto_2pct": ev2,
                "pareto_5pct": ev5,
                "valfrozen_2pct": vf2["test_valfrozen_sav_pct"],
                "valfrozen_jct_2pct": vf2["test_valfrozen_jct_pct"],
                "valfrozen_5pct": vf5["test_valfrozen_sav_pct"],
                "valfrozen_jct_5pct": vf5["test_valfrozen_jct_pct"],
                "max_pulled_jobs": int(sub_t["pulled_jobs"].max()),
            }
        )
    sum_df = pd.DataFrame(sum_rows)
    sum_df.to_csv(RESULTS_DIR / "j_pull_migration_summary.csv", index=False)
    print(sum_df.to_string(index=False))
    print(f"\n[Module J DONE] Elapsed {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
