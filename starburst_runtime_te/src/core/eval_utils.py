"""Shared evaluation helpers: descriptive test Pareto envelopes & zero-hindsight val-frozen deployment."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd


def monotone_pareto_interp(sub: pd.DataFrame, targets: List[float]) -> Dict[float, float]:
    """Interpolate savings on the monotone envelope of finite (jct_increase_pct, cost_savings_pct)."""
    clean = sub.replace([np.inf, -np.inf], np.nan).dropna(subset=["jct_increase_pct", "cost_savings_pct"])
    if len(clean) == 0:
        return {float(t): float("nan") for t in targets}
    sub_s = clean.sort_values("jct_increase_pct").copy()
    x = sub_s["jct_increase_pct"].to_numpy(dtype=np.float64)
    y = sub_s["cost_savings_pct"].to_numpy(dtype=np.float64)
    x = np.concatenate(([0.0], x))
    y = np.concatenate(([0.0], y))
    order = np.argsort(x)
    x = x[order]
    y = y[order]
    y_env = np.maximum.accumulate(y)
    uniq_x = np.unique(x)
    agg_x = [float(xv) for xv in uniq_x]
    agg_y = [float(np.max(y_env[x == xv])) for xv in uniq_x]
    agg_x_arr = np.asarray(agg_x, dtype=np.float64)
    agg_y_arr = np.asarray(agg_y, dtype=np.float64)

    res: Dict[float, float] = {}
    for t in targets:
        res[t] = float("nan") if t > agg_x_arr[-1] else float(np.interp(t, agg_x_arr, agg_y_arr))
    return res


def evaluate_envelope_under_cap(
    sub: pd.DataFrame,
    target_jct_pct: float,
    cost_col: str = "cost_savings_pct",
    jct_col: str = "jct_increase_pct",
    factor_col: str = "factor",
) -> Dict[str, Any]:
    """Descriptive retrospective summary of one sweep at a JCT target.

    Returns both the interpolated Pareto frontier (`pareto_interp_pct`, NaN if grid does
    not reach target) and the best finite grid point with jct_increase <= target (`env_best_sav_pct`,
    falling back to No-Wait 0% if no factor achieves positive savings under cap).
    """
    renamed = sub.rename(columns={jct_col: "jct_increase_pct", cost_col: "cost_savings_pct"})
    interp = monotone_pareto_interp(renamed, [float(target_jct_pct)])[float(target_jct_pct)]

    clean = sub.replace([np.inf, -np.inf], np.nan).dropna(subset=[jct_col, cost_col])
    feasible = clean[clean[jct_col] <= float(target_jct_pct) + 1e-12]
    if len(feasible) == 0:
        return {
            "pareto_interp_pct": float(interp),
            "env_best_sav_pct": 0.0,
            "env_best_jct_pct": 0.0,
            "env_best_factor": 0.0,
            "is_zero_fallback": True,
        }

    best_row = feasible.sort_values([cost_col, jct_col], ascending=[False, True]).iloc[0]
    best_sav = float(best_row[cost_col])
    if best_sav <= 0.0:
        return {
            "pareto_interp_pct": float(interp),
            "env_best_sav_pct": 0.0,
            "env_best_jct_pct": 0.0,
            "env_best_factor": 0.0,
            "is_zero_fallback": True,
        }

    return {
        "pareto_interp_pct": float(interp),
        "env_best_sav_pct": best_sav,
        "env_best_jct_pct": float(best_row[jct_col]),
        "env_best_factor": float(best_row[factor_col]) if factor_col in best_row else float("nan"),
        "is_zero_fallback": False,
    }


def evaluate_val_frozen_policy(
    df_val: pd.DataFrame,
    df_test: pd.DataFrame,
    target_jct_pct: float,
    cost_col: str = "cost_savings_pct",
    jct_col: str = "jct_increase_pct",
    factor_col: str = "factor",
) -> Dict[str, Any]:
    """Zero-hindsight deployment evaluation: select factor strictly on df_val, evaluate on df_test."""
    val_clean = df_val.replace([np.inf, -np.inf], np.nan).dropna(subset=[jct_col, cost_col])
    val_feas = val_clean[val_clean[jct_col] <= float(target_jct_pct) + 1e-12]
    if len(val_feas) == 0:
        return {
            "val_selected_factor": 0.0,
            "val_sav_pct": 0.0,
            "val_jct_pct": 0.0,
            "test_valfrozen_sav_pct": 0.0,
            "test_valfrozen_jct_pct": 0.0,
            "test_cap_overshoot_pp": -float(target_jct_pct),
        }

    best_val = val_feas.sort_values([cost_col, jct_col], ascending=[False, True]).iloc[0]
    if float(best_val[cost_col]) <= 0.0:
        return {
            "val_selected_factor": 0.0,
            "val_sav_pct": 0.0,
            "val_jct_pct": 0.0,
            "test_valfrozen_sav_pct": 0.0,
            "test_valfrozen_jct_pct": 0.0,
            "test_cap_overshoot_pp": -float(target_jct_pct),
        }

    sel_f = float(best_val[factor_col])
    diffs = (df_test[factor_col] - sel_f).abs()
    idx_closest = int(diffs.argmin())
    if float(diffs.iloc[idx_closest]) > 1e-6:
        raise KeyError(
            f"Validation-selected factor {sel_f} missing from test grid (nearest={float(df_test.iloc[idx_closest][factor_col])})"
        )
    t_row = df_test.iloc[idx_closest]
    t_jct = float(t_row[jct_col])
    return {
        "val_selected_factor": sel_f,
        "val_sav_pct": float(best_val[cost_col]),
        "val_jct_pct": float(best_val[jct_col]),
        "test_valfrozen_sav_pct": float(t_row[cost_col]),
        "test_valfrozen_jct_pct": t_jct,
        "test_cap_overshoot_pp": t_jct - float(target_jct_pct),
    }
