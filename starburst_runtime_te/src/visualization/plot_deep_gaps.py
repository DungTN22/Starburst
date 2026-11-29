"""Generate publication figures fig5-fig7 (PNG + SVG) for the two deep scientific gaps."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import ASSETS_DIR as DELIV_ASSETS, FIGURES_DIR, PROJECT_ROOT as BASE_DIR, RESULTS_DIR  # noqa: E402


def _configure_matplotlib() -> None:
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 11.2,
            "axes.labelsize": 10.2,
            "legend.fontsize": 8.4,
            "xtick.labelsize": 9.2,
            "ytick.labelsize": 9.2,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.dpi": 150,
        }
    )


def _plot_curve(ax, df: pd.DataFrame, pol: str, label: str, color: str, ls: str = "-", lw: float = 2.0, marker: str | None = None, ms: float = 4.2, zorder: int = 5) -> None:
    sub = df[df["policy"] == pol].sort_values("jct_increase_pct")
    if sub.empty:
        return
    x = np.concatenate(([0.0], sub["jct_increase_pct"].to_numpy(dtype=float)))
    y = np.concatenate(([0.0], sub["cost_savings_pct"].to_numpy(dtype=float)))
    # Monotone upper Pareto envelope so crossings remain easy to read
    order = np.argsort(x)
    x = x[order]
    y = np.maximum.accumulate(y[order])
    ax.plot(x, y, label=label, color=color, linestyle=ls, linewidth=lw, marker=marker, markersize=ms, zorder=zorder, alpha=0.93)


def plot_fig5_gap1_mechanism_and_power() -> None:
    pareto = pd.read_csv(RESULTS_DIR / "gap1_mechanism_pareto.csv")
    matched = pd.read_csv(RESULTS_DIR / "gap1_mechanism_matched_jct.csv").set_index("policy")
    proto = json.loads((RESULTS_DIR / "gap1_deep_protocol.json").read_text(encoding="utf-8"))
    g_tw = proto["best_gamma_by_base"]["catboost_tweedie"]
    g_lg = proto["best_gamma_by_base"]["catboost_log"]

    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.5), sharey=True)

    # Panel A: Mechanism Decomposition
    ax = axes[0]
    mech_specs = [
        ("oracle_compute", "Oracle Compute-Wait (t)", "#111827", "-", 2.4, "o", 9),
        ("lognormal_unbiased_s1", "Unbiased Lognormal (sigma=1, E[pred]=t)", "#0284c7", "-", 2.1, "s", 8),
        ("gaussian_e50", "App. A.6 Gaussian (e=50%, E[pred]=t)", "#6b7280", "--", 1.9, None, 7),
        ("shrunk_oracle_p05", "Shrunk Oracle t^0.5 (Spearman=1.000)", "#d97706", "-.", 2.0, "^", 6),
        ("shrunk_oracle_p03", "Shrunk Oracle t^0.3 (Spearman=1.000)", "#dc2626", "-.", 2.0, "v", 6),
        ("shrunk_linear_025", "Linear Shrink 0.25t + 0.75mu (Spearman=1.000)", "#7c3aed", ":", 2.1, "d", 6),
    ]
    for pol, lbl, col, ls, lw, mk, zo in mech_specs:
        _plot_curve(ax, pareto, pol, lbl, col, ls, lw, mk, 4.2, zo)

    ax.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.1)
    s_ora = float(matched.loc["oracle_compute", "sav_at_5pct_jct"])
    s_ln = float(matched.loc["lognormal_unbiased_s1", "sav_at_5pct_jct"])
    s_lin = float(matched.loc["shrunk_linear_025", "sav_at_5pct_jct"])
    ax.annotate(
        f"Unbiased noise keeps {s_ln:.1f}% ({100*s_ln/s_ora:.1f}% Oracle)",
        xy=(5.0, s_ln),
        xytext=(5.45, 29.0),
        fontsize=8.2,
        color="#0369a1",
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#7dd3fc", alpha=0.95),
        arrowprops=dict(arrowstyle="->", color="#0284c7", lw=1.1),
    )
    ax.annotate(
        f"Spearman=1.000 + shrinkage\nfalls to {s_lin:.1f}% (-{s_ora - s_lin:.1f} pp)",
        xy=(5.0, s_lin),
        xytext=(5.45, 43.0),
        fontsize=8.2,
        color="#6d28d9",
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#c4b5fd", alpha=0.95),
        arrowprops=dict(arrowstyle="->", color="#7c3aed", lw=1.1),
    )
    ax.set_xlim(-0.2, 12.2)
    ax.set_ylim(-1.0, 98.0)
    ax.set_xlabel("Avg JCT Increase vs. No-Wait (%)")
    ax.set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    ax.set_title("(a) Mechanism: Tail Shrinkage vs. Unbiased Noise (Helios 64n)")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=True, fontsize=8.0)

    # Panel B: Causal Power-Law Rescue & Heteroscedastic Uncertainty
    ax2 = axes[1]
    rescue_specs = [
        ("oracle_compute", "Oracle Compute-Wait", "#111827", "-", 2.4, "o", 9),
        ("catboost_tweedie_pow", f"CatBoost-Tweedie + Power-Law (g={g_tw:.1f})", "#047857", "-", 2.4, "P", 8),
        ("catboost_tweedie", "CatBoost-Tweedie (g=1.0)", "#10b981", "--", 2.0, "p", 7),
        ("resource_wait", "Resource-Wait (No-TE)", "#0891b2", "-.", 1.9, "d", 6),
        ("catboost_ln_unc", "CatBoost RMSEWithUncertainty", "#7c3aed", "-", 1.9, "^", 6),
        ("catboost_log", "CatBoost-Log (g=1.0)", "#2563eb", "--", 1.8, "s", 5),
        ("catboost_log_pow", f"CatBoost-Log + Power-Law (g={g_lg:.1f})", "#1e40af", ":", 1.9, "X", 5),
        ("hist_median", "Hist-Median (g=1.0, No-AI)", "#db2777", "-.", 1.7, "x", 4),
    ]
    for pol, lbl, col, ls, lw, mk, zo in rescue_specs:
        _plot_curve(ax2, pareto, pol, lbl, col, ls, lw, mk, 4.2, zo)

    ax2.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.1)
    s_tw1 = float(matched.loc["catboost_tweedie", "sav_at_5pct_jct"])
    s_twp = float(matched.loc["catboost_tweedie_pow", "sav_at_5pct_jct"])
    ax2.annotate(
        f"g={g_tw:.1f}: {s_twp:.1f}% vs {s_tw1:.1f}% (+5% JCT)\n(+7.6 pp at +1% JCT)",
        xy=(5.0, s_twp),
        xytext=(5.85, 16.0),
        fontsize=8.2,
        color="#065f46",
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0fdf4", edgecolor="#86efac", alpha=0.96),
        arrowprops=dict(arrowstyle="->", color="#047857", lw=1.1),
    )
    ax2.set_xlim(-0.2, 12.2)
    ax2.set_xlabel("Avg JCT Increase vs. No-Wait (%)")
    ax2.set_title("(b) Power-Law Calibration (Val-Tuned) & Log-Uncertainty")
    ax2.grid(True, linestyle="--", alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=True, fontsize=8.0)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig5_gap1_mechanism_and_power.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGURES_DIR / "fig5_gap1_mechanism_and_power.svg", bbox_inches="tight")
    plt.close(fig)


def plot_fig6_philly_cross_trace() -> None:
    ph_pareto = pd.read_csv(RESULTS_DIR / "philly_pareto_test.csv")
    ph_matched = pd.read_csv(RESULTS_DIR / "philly_matched_jct_test.csv").set_index("policy")
    he_matched = pd.read_csv(RESULTS_DIR / "pareto_matched_jct_test.csv")
    he_m5 = he_matched[he_matched["target_jct_increase_pct"] == 5.0].set_index("policy")

    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.4))

    # Panel A: Philly 36-node Pareto Frontier
    ax = axes[0]
    ph_specs = [
        ("oracle_compute", "Oracle Compute-Wait", "#111827", "-", 2.4, "o", 9),
        ("gaussian_e50", "App. A.6 Gaussian (e=50%)", "#6b7280", "--", 1.8, None, 7),
        ("catboost_tweedie", "Compute-Wait + CatBoost-Tweedie", "#059669", "-", 2.3, "P", 8),
        ("hist_median", "Compute-Wait + Hist-Median", "#db2777", "-.", 1.8, "x", 6),
        ("catboost_log", "Compute-Wait + CatBoost-Log", "#2563eb", "-", 1.8, "s", 6),
        ("hist_mean", "Compute-Wait + Hist-Mean", "#dc2626", "-", 1.8, "h", 5),
        ("selective_hybrid_hist", "Selective Hybrid (Hist-Mean)", "#ea580c", "-", 2.0, "D", 7),
        ("selective_hybrid_tweedie", "Selective Hybrid (Tweedie)", "#047857", "--", 2.0, "v", 7),
        ("star_wait", "Star-Wait (No-TE, preempt)", "#d97706", ":", 2.3, "*", 7),
        ("resource_wait", "Resource-Wait (No-TE)", "#0891b2", "-.", 1.8, "d", 5),
    ]
    for pol, lbl, col, ls, lw, mk, zo in ph_specs:
        _plot_curve(ax, ph_pareto, pol, lbl, col, ls, lw, mk, 4.2, zo)

    ax.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.1)
    ax.set_xlim(-0.2, 12.2)
    ax.set_ylim(-0.5, 36.0)
    ax.set_xlabel("Avg JCT Increase vs. No-Wait (%)")
    ax.set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    ax.set_title("(a) Microsoft Philly Test Pareto (36 Nodes, Load s = 0.912)")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=True, fontsize=7.9)

    # Panel B: Cross-Trace Oracle Retention at +5% JCT
    ax2 = axes[1]
    comp_pols = [
        ("gaussian_e50", "Gauss e50\n(App A.6)"),
        ("catboost_tweedie", "CatBoost\nTweedie"),
        ("hist_mean", "Hist-Mean\n(No-AI)"),
        ("catboost_log", "CatBoost\nLog"),
        ("hist_median", "Hist-Med\n(No-AI)"),
        ("star_wait", "Star-Wait\n(No-TE)"),
        ("resource_wait", "Res-Wait\n(No-TE)"),
    ]
    he_vals = [float(he_m5.loc[p, "retention_vs_oracle_pct"]) for p, _ in comp_pols]
    ph_vals = [float(ph_matched.loc[p, "oracle_retention_5pct"]) for p, _ in comp_pols]

    idx = np.arange(len(comp_pols))
    w = 0.36
    b1 = ax2.bar(idx - w / 2, he_vals, width=w, label="Helios Venus (64 Nodes, s=0.911)", color="#2563eb", edgecolor="#1e3a8a")
    b2 = ax2.bar(idx + w / 2, ph_vals, width=w, label="Microsoft Philly (36 Nodes, s=0.912)", color="#10b981", edgecolor="#065f46")

    for r in list(b1) + list(b2):
        h = r.get_height()
        ax2.text(r.get_x() + r.get_width() / 2, h + 1.0, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.8)

    ax2.set_xticks(idx)
    ax2.set_xticklabels([lbl for _, lbl in comp_pols], fontsize=8.4)
    ax2.set_ylabel("Oracle Cost-Savings Retention at +5% JCT (%)")
    ax2.set_title("(b) Cross-Trace Generalization: Oracle Retention (+5% JCT)")
    ax2.set_ylim(0, 108.0)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=1, frameon=True, fontsize=8.5)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig6_philly_cross_trace.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGURES_DIR / "fig6_philly_cross_trace.svg", bbox_inches="tight")
    plt.close(fig)


def plot_fig7_gap2_realistic_preemption() -> None:
    sel_pareto = pd.read_csv(RESULTS_DIR / "gap2_selective_pareto.csv")
    np_sum = pd.read_csv(RESULTS_DIR / "gap2_nonpreemptible_summary.csv")
    ovh_sum = pd.read_csv(RESULTS_DIR / "gap2_gpu_scaled_overhead.csv")
    proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 3, figsize=(15.8, 5.2))

    # Panel A: Cost-Gated Selective Hybrid vs Ungated vs Star-Wait
    ax = axes[0]
    specs_a = [
        ("oracle_compute", "Oracle Compute-Wait", "#111827", "-", 2.2, "o", 9),
        ("star_wait", "Star-Wait (No-TE)", "#d97706", ":", 2.2, "*", 8),
        ("selective_hybrid_tweedie", "Selective Hybrid + Tweedie", "#047857", "-", 2.3, "P", 8),
        ("hybrid_star_tweedie", "Un-gated Hybrid + Tweedie", "#10b981", "--", 1.8, "p", 6),
        ("selective_hybrid_hist", "Selective Hybrid + Hist-Mean", "#ea580c", "-", 2.1, "D", 7),
        ("hybrid_star_hist", "Un-gated Hybrid + Hist", "#fb923c", "--", 1.7, "d", 5),
        ("catboost_tweedie", "CatBoost-Tweedie (0 preempt)", "#2563eb", "-.", 2.0, "s", 6),
    ]
    for pol, lbl, col, ls, lw, mk, zo in specs_a:
        _plot_curve(ax, sel_pareto, pol, lbl, col, ls, lw, mk, 4.0, zo)

    cfg_tw = proto["best_selective_cfg"]["tweedie"]
    cfg_h = proto["best_selective_cfg"]["hist"]
    ax.text(
        4.3,
        14.0,
        f"Trigger rate reduction:\nTweedie: {cfg_tw['ungated_test_trigger_pct']:.1f}% -> {cfg_tw['test_trigger_pct']:.1f}%\n"
        f"Hist-Mean: {cfg_h['ungated_test_trigger_pct']:.1f}% -> {cfg_h['test_trigger_pct']:.1f}%",
        fontsize=7.8,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f0fdf4", edgecolor="#86efac"),
    )
    ax.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.0)
    ax.set_xlim(-0.2, 11.5)
    ax.set_ylim(-1.0, 94.0)
    ax.set_xlabel("Avg JCT Increase vs. No-Wait (%)")
    ax.set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    ax.set_title("(a) Cost-Gated Selective Hybrid (Helios 64n)")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, frameon=True, fontsize=7.6)

    # Panel B: Non-preemptible Job Fraction (0% -> 100%) at +2% and +5% JCT
    ax2 = axes[1]
    np_styles = [
        ("oracle_compute", "Oracle Compute-Wait (0 pre)", "#111827", "-", "o"),
        ("catboost_tweedie", "CatBoost-Tweedie (0 pre)", "#2563eb", "--", "s"),
        ("selective_hybrid_tweedie", "Selective Hybrid + Tweedie", "#047857", "-", "P"),
        ("selective_hybrid_hist", "Selective Hybrid + Hist-Mean", "#ea580c", "-", "D"),
        ("star_wait", "Star-Wait (No-TE)", "#d97706", ":", "*"),
    ]
    for pol, lbl, col, ls, mk in np_styles:
        sub = np_sum[np_sum["policy"] == pol].dropna(subset=["sav_at_2pct_jct"])
        grp = sub.groupby("p_nonpreempt")["sav_at_2pct_jct"].agg(["mean", "std"]).reset_index().sort_values("p_nonpreempt")
        x = 100.0 * grp["p_nonpreempt"].to_numpy()
        y = grp["mean"].to_numpy()
        yerr = grp["std"].fillna(0.0).to_numpy()
        ax2.errorbar(x, y, yerr=yerr, label=lbl, color=col, linestyle=ls, marker=mk, linewidth=2.1, markersize=5.2, capsize=3)

    ax2.annotate(
        "Star-Wait cannot reach +2% JCT\nat >=75% non-preemptible (drops to 0)",
        xy=(50.0, 23.7),
        xytext=(38.0, 8.5),
        fontsize=7.7,
        color="#b45309",
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#d97706", lw=1.0),
    )
    ax2.set_xticks([0, 25, 50, 75, 100])
    ax2.set_xlabel("Non-Preemptible Job Fraction (%)")
    ax2.set_ylabel("Cloud Cost Savings at +2% JCT (%)")
    ax2.set_title("(b) Partial Non-Preemptible Workloads (+2% JCT)")
    ax2.set_ylim(-2.0, 68.0)
    ax2.grid(True, linestyle="--", alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, frameon=True, fontsize=7.6)

    # Panel C: GPU-proportional Preemption Overhead across 48, 64, 80 nodes (at +2% JCT, valid on all loads)
    ax3 = axes[2]
    reg_order = ["ideal", "moderate_2m_1m", "heavy_5m_2m"]
    reg_labels = {"ideal": "0m\nIdeal", "moderate_2m_1m": "2m+1m/GPU\n(10m @8G)", "heavy_5m_2m": "5m+2m/GPU\n(21m @8G)"}
    cs_colors = {48: "#dc2626", 64: "#2563eb", 80: "#059669"}
    x_pos = np.arange(len(reg_order))
    for cs in [48, 64, 80]:
        col = cs_colors[cs]
        sw_y = [float(ovh_sum[(ovh_sum["cluster_size"] == cs) & (ovh_sum["regime"] == rg) & (ovh_sum["policy"] == "star_wait")]["sav_at_2pct_jct"].iloc[0]) for rg in reg_order]
        st_y = [float(ovh_sum[(ovh_sum["cluster_size"] == cs) & (ovh_sum["regime"] == rg) & (ovh_sum["policy"] == "selective_hybrid_tweedie")]["sav_at_2pct_jct"].iloc[0]) for rg in reg_order]
        tw_val = float(ovh_sum[(ovh_sum["cluster_size"] == cs) & (ovh_sum["policy"] == "catboost_tweedie")]["sav_at_2pct_jct"].iloc[0])
        ax3.plot(x_pos, st_y, color=col, linestyle="-", marker="P", lw=2.1, ms=5.2, label=f"{cs}n Sel-Hyb-Tw")
        ax3.plot(x_pos, sw_y, color=col, linestyle=":", marker="*", lw=2.0, ms=6.2, label=f"{cs}n Star-Wait")
        ax3.axhline(tw_val, color=col, linestyle="--", lw=1.3, alpha=0.70, label=f"{cs}n CB-Tweedie (0 pre)")

    ax3.set_xticks(x_pos)
    ax3.set_xticklabels([reg_labels[r] for r in reg_order], fontsize=8.4)
    ax3.set_xlabel("GPU-Proportional Preemption Overhead Regime")
    ax3.set_ylabel("Cloud Cost Savings at +2% JCT (%)")
    ax3.set_title("(c) GPU-Scaled Overhead at +2% JCT (48/64/80n)")
    ax3.set_ylim(-2.0, 99.0)
    ax3.grid(True, linestyle="--", alpha=0.35)
    ax3.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, frameon=True, fontsize=7.0)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig7_gap2_realistic_preemption.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGURES_DIR / "fig7_gap2_realistic_preemption.svg", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    DELIV_ASSETS.mkdir(parents=True, exist_ok=True)
    _configure_matplotlib()

    plot_fig5_gap1_mechanism_and_power()
    plot_fig6_philly_cross_trace()
    plot_fig7_gap2_realistic_preemption()

    for name in (
        "fig5_gap1_mechanism_and_power.png",
        "fig6_philly_cross_trace.png",
        "fig7_gap2_realistic_preemption.png",
    ):
        shutil.copy2(FIGURES_DIR / name, DELIV_ASSETS / name)
        print("Saved & copied asset:", DELIV_ASSETS / name)


if __name__ == "__main__":
    main()
