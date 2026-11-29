"""Generate publication-grade figures (PNG + SVG) and summary diagnostics."""

from __future__ import annotations

import json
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

from core.paths import FIGURES_DIR, PROJECT_ROOT as BASE_DIR, RESULTS_DIR  # noqa: E402

POLICY_STYLES = {
    "oracle_compute": {"label": "Oracle Compute-Wait", "color": "#111827", "ls": "-", "lw": 2.4, "marker": "o", "ms": 4.2, "zorder": 9},
    "gaussian_e50": {"label": "Gaussian e=50% (App. A.6)", "color": "#6b7280", "ls": "--", "lw": 1.8, "marker": None, "ms": 0, "zorder": 6},
    "gaussian_e100": {"label": "Gaussian e=100% (App. A.6)", "color": "#9ca3af", "ls": "--", "lw": 1.7, "marker": "^", "ms": 3.8, "zorder": 5},
    "hybrid_star_tweedie": {"label": "Hybrid Star-Wait + Tweedie", "color": "#047857", "ls": "-", "lw": 2.4, "marker": "P", "ms": 5.2, "zorder": 8},
    "hybrid_star_cb": {"label": "Hybrid Star-Wait + CatBoost-Q80", "color": "#4f46e5", "ls": "-", "lw": 2.1, "marker": "X", "ms": 4.8, "zorder": 7},
    "hybrid_star_hist": {"label": "Hybrid Star-Wait + Hist-Mean (No-AI)", "color": "#ea580c", "ls": "-", "lw": 2.2, "marker": "D", "ms": 4.5, "zorder": 8},
    "star_wait": {"label": "Star-Wait (No-TE, preempt)", "color": "#d97706", "ls": ":", "lw": 2.2, "marker": "*", "ms": 6.5, "zorder": 7},
    "catboost_tweedie": {"label": "Compute-Wait + CatBoost-Tweedie", "color": "#059669", "ls": "-", "lw": 2.2, "marker": "p", "ms": 4.6, "zorder": 7},
    "catboost_log": {"label": "Compute-Wait + CatBoost-Log", "color": "#2563eb", "ls": "-", "lw": 1.9, "marker": "s", "ms": 3.8, "zorder": 6},
    "catboost_q80": {"label": "Compute-Wait + CatBoost-Q80", "color": "#7c3aed", "ls": "-", "lw": 1.8, "marker": "v", "ms": 3.8, "zorder": 5},
    "hist_mean": {"label": "Compute-Wait + Hist-Mean (No-AI)", "color": "#dc2626", "ls": "-", "lw": 2.0, "marker": "h", "ms": 4.2, "zorder": 6},
    "hist_median": {"label": "Compute-Wait + Hist-Median (No-AI)", "color": "#db2777", "ls": "-.", "lw": 1.7, "marker": "x", "ms": 4.2, "zorder": 5},
    "resource_wait": {"label": "Resource-Wait (No-TE)", "color": "#0891b2", "ls": "-.", "lw": 1.7, "marker": "d", "ms": 3.8, "zorder": 5},
    "constant_wait": {"label": "Constant-Wait", "color": "#78716c", "ls": ":", "lw": 1.5, "marker": None, "ms": 0, "zorder": 4},
}


def _configure_matplotlib() -> None:
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 11.5,
            "axes.labelsize": 10.5,
            "legend.fontsize": 8.5,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.dpi": 150,
        }
    )


def plot_fig1_pareto(test_pareto: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(8.6, 5.4))

    order = [
        "oracle_compute",
        "gaussian_e50",
        "gaussian_e100",
        "hybrid_star_tweedie",
        "hybrid_star_cb",
        "hybrid_star_hist",
        "star_wait",
        "catboost_tweedie",
        "catboost_log",
        "catboost_q80",
        "hist_mean",
        "hist_median",
        "resource_wait",
        "constant_wait",
    ]
    for pol in order:
        sub = test_pareto[test_pareto["policy"] == pol].sort_values("jct_increase_pct")
        if sub.empty:
            continue
        st = POLICY_STYLES[pol]
        # Prepend (0, 0) No-Wait anchor for clean frontier plotting
        x = np.concatenate(([0.0], sub["jct_increase_pct"].to_numpy()))
        y = np.concatenate(([0.0], sub["cost_savings_pct"].to_numpy()))
        ax.plot(
            x,
            y,
            label=st["label"],
            color=st["color"],
            linestyle=st["ls"],
            linewidth=st["lw"],
            marker=st["marker"],
            markersize=st["ms"],
            zorder=st["zorder"],
            alpha=0.92,
        )

    ax.set_xlim(-0.2, 12.2)
    ax.set_ylim(-1.0, max(50.0, float(test_pareto.loc[test_pareto["jct_increase_pct"] <= 12.5, "cost_savings_pct"].max()) + 4.0))
    ax.set_xlabel("Average JCT Increase vs. No-Wait (%)")
    ax.set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    ax.set_title("Helios Test (64 Nodes, 8 GPU/node): Cost-JCT Pareto Frontier")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), frameon=True, framealpha=0.95, ncol=3)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig1_pareto_64nodes.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGURES_DIR / "fig1_pareto_64nodes.svg", bbox_inches="tight")
    plt.close(fig)


def plot_fig2_load_sweep(load_df: pd.DataFrame, best_cb: str) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.8))
    nodes = sorted(load_df["cluster_size"].unique())
    load_map = load_df.groupby("cluster_size")["system_load_s"].first().to_dict()

    pols = [
        "oracle_compute",
        "gaussian_e50",
        "hybrid_star_tweedie",
        "hybrid_star_cb",
        "hybrid_star_hist",
        "star_wait",
        "catboost_tweedie",
        best_cb,
        "hist_mean",
        "hist_median",
        "resource_wait",
        "constant_wait",
    ]
    if "catboost_log" not in pols and "catboost_log" in load_df["policy"].unique():
        pols.insert(5, "catboost_log")

    for pol in pols:
        sub = load_df[load_df["policy"] == pol].sort_values("cluster_size")
        if sub.empty:
            continue
        st = POLICY_STYLES[pol]
        x = sub["cluster_size"].to_numpy()
        axes[0].plot(x, sub["cost_savings_pct"], label=st["label"], color=st["color"], ls=st["ls"], lw=st["lw"], marker=st["marker"], ms=st["ms"])
        axes[1].plot(x, sub["jct_increase_pct"], label=st["label"], color=st["color"], ls=st["ls"], lw=st["lw"], marker=st["marker"], ms=st["ms"])
        axes[2].plot(x, 100.0 * sub["cluster_utilization"], label=st["label"], color=st["color"], ls=st["ls"], lw=st["lw"], marker=st["marker"], ms=st["ms"])

    # Also plot No-Wait on utilization panel
    nw = load_df[load_df["policy"] == "no_wait"].sort_values("cluster_size")
    axes[2].plot(nw["cluster_size"], 100.0 * nw["cluster_utilization"], label="No-Wait", color="#0f172a", ls=":", lw=1.6)

    xtick_labels = [f"{n}\n{load_map[n]:.2f}" for n in nodes]
    for ax in axes:
        ax.set_xticks(nodes)
        ax.set_xticklabels(xtick_labels, fontsize=7.8)
        ax.set_xlabel("Cluster Nodes (top) / System Load s (bottom)")
        ax.grid(True, linestyle="--", alpha=0.35)

    axes[0].set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    axes[0].set_title("(a) Cloud Cost Savings")
    axes[1].set_ylabel("Avg JCT Increase vs. No-Wait (%)")
    axes[1].set_title("(b) Average JCT Overhead")
    axes[2].set_ylabel("Cluster GPU Utilization (%)")
    axes[2].set_title("(c) Local Cluster Utilization")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=5, frameon=True, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("Helios Test Load Sweep (Val-Calibrated at +5% JCT)", y=1.01, fontsize=12)
    fig.tight_layout(rect=[0, 0.12, 1, 0.98])
    fig.savefig(FIGURES_DIR / "fig2_load_sweep.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGURES_DIR / "fig2_load_sweep.svg", bbox_inches="tight")
    plt.close(fig)


def plot_fig3_diagnostics(dec_df: pd.DataFrame, matched_df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.7))

    # Panel (a): Decile calibration
    ax = axes[0]
    true_mean = dec_df["true_mean_min"].to_numpy()
    ax.plot(true_mean, true_mean, color="#111827", ls="-", lw=1.8, label="Oracle (y = x)")
    diag_pols = [
        ("gaussian_e50", "Gaussian e=50% (App. A.6)", "#6b7280", "--", None),
        ("gaussian_e100", "Gaussian e=100% (App. A.6)", "#9ca3af", "--", "^"),
        ("catboost_tweedie", "CatBoost-Tweedie", "#059669", "-", "D"),
        ("catboost_log", "CatBoost-Log", "#2563eb", "-", "s"),
        ("catboost_q80", "CatBoost-Q80", "#7c3aed", "-", "v"),
        ("hist_mean", "Hist-Mean", "#dc2626", "-", "P"),
        ("hist_median", "Hist-Median", "#db2777", "-.", "x"),
    ]
    for pcol, lbl, col, ls, mk in diag_pols:
        ax.plot(true_mean, dec_df[f"{pcol}_mean_min"], label=lbl, color=col, ls=ls, lw=1.9, marker=mk, ms=4.2)

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("True Runtime Decile Mean (minutes, log scale)")
    ax.set_ylabel("Predicted Runtime Mean (minutes, log scale)")
    ax.set_title("(a) Heavy-Tail Calibration Across True Runtime Deciles")
    ax.grid(True, which="both", linestyle="--", alpha=0.3)
    ax.legend(loc="upper left", fontsize=8, frameon=True)

    # Panel (b): Matched-JCT bars at +2% and +5%
    ax2 = axes[1]
    bar_pols = [
        "oracle_compute",
        "gaussian_e50",
        "gaussian_e100",
        "hybrid_star_tweedie",
        "hybrid_star_cb",
        "hybrid_star_hist",
        "star_wait",
        "catboost_tweedie",
        "catboost_log",
        "catboost_q80",
        "hist_mean",
        "hist_median",
        "resource_wait",
    ]
    short_names = {
        "oracle_compute": "Oracle",
        "gaussian_e50": "Gauss e50",
        "gaussian_e100": "Gauss e100",
        "hybrid_star_tweedie": "Hyb-Star Tw",
        "hybrid_star_cb": "Hyb-Star Q80",
        "hybrid_star_hist": "Hyb-Star Hist",
        "star_wait": "Star-Wait",
        "catboost_tweedie": "CB-Tweedie",
        "catboost_log": "CB-Log",
        "catboost_q80": "CB-Q80",
        "hist_mean": "Hist-Mean",
        "hist_median": "Hist-Med",
        "resource_wait": "Res-Wait",
    }
    m2 = matched_df[matched_df["target_jct_increase_pct"] == 2.0].set_index("policy")["cost_savings_pct"]
    m5 = matched_df[matched_df["target_jct_increase_pct"] == 5.0].set_index("policy")["cost_savings_pct"]

    idx = np.arange(len(bar_pols))
    w = 0.36
    vals2 = [float(m2.get(p, np.nan)) for p in bar_pols]
    vals5 = [float(m5.get(p, np.nan)) for p in bar_pols]

    b1 = ax2.bar(idx - w / 2, vals2, width=w, label="+2% JCT Budget", color="#60a5fa", edgecolor="#1e3a8a", linewidth=0.6)
    b2 = ax2.bar(idx + w / 2, vals5, width=w, label="+5% JCT Budget", color="#2563eb", edgecolor="#1e3a8a", linewidth=0.6)

    for rect in list(b1) + list(b2):
        h = rect.get_height()
        if not np.isnan(h):
            ax2.text(rect.get_x() + rect.get_width() / 2, h + 0.6, f"{h:.1f}", ha="center", va="bottom", fontsize=7.2)

    ax2.set_xticks(idx)
    ax2.set_xticklabels([short_names[p] for p in bar_pols], rotation=28, ha="right", fontsize=8.5)
    ax2.set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    ax2.set_title("(b) Matched-JCT Cloud Cost Savings (64 Nodes, Test)")
    ax2.set_ylim(0, max(vals5) + 7.0)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax2.legend(loc="upper right", frameon=True)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig3_real_vs_a6_diagnostics.png", dpi=300)
    fig.savefig(FIGURES_DIR / "fig3_real_vs_a6_diagnostics.svg")
    plt.close(fig)


def plot_fig4_preemption_sensitivity(ovh_sum_df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.6), sharey=True)
    ovhs = sorted(ovh_sum_df["overhead_min"].unique())

    preempt_pols = ["star_wait", "hybrid_star_tweedie", "hybrid_star_cb", "hybrid_star_hist"]
    static_pols = ["oracle_compute", "catboost_tweedie", "hist_mean", "resource_wait"]

    for ax, t_pct, title in zip(
        axes,
        [2.0, 5.0],
        ["(a) Matched +2% Avg JCT Budget", "(b) Matched +5% Avg JCT Budget"],
    ):
        sub_t = ovh_sum_df[ovh_sum_df["target_jct_increase_pct"] == t_pct]
        for sp in static_pols:
            st = POLICY_STYLES[sp]
            val = float(sub_t.loc[sub_t["policy"] == sp, "cost_savings_pct"].iloc[0])
            ax.axhline(
                val,
                color=st["color"],
                linestyle="--" if sp != "oracle_compute" else "-",
                linewidth=1.7,
                label=f"{st['label']} (0 preempt)",
                alpha=0.85,
            )
        for pp in preempt_pols:
            st = POLICY_STYLES[pp]
            s = sub_t[sub_t["policy"] == pp].sort_values("overhead_min")
            ax.plot(
                s["overhead_min"],
                s["cost_savings_pct"],
                color=st["color"],
                linestyle=st["ls"],
                linewidth=2.3,
                marker=st["marker"] or "o",
                markersize=5.5,
                label=st["label"],
            )
        ax.set_xticks(ovhs)
        ax.set_xlabel("Cloud Preemption / Checkpoint Overhead (minutes)")
        ax.set_title(title)
        ax.grid(True, linestyle="--", alpha=0.35)

    axes[0].set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=True, bbox_to_anchor=(0.5, -0.04), fontsize=8.2)
    fig.suptitle("Preemption Overhead Sensitivity (Helios Test, 64 Nodes)", y=1.01, fontsize=12)
    fig.tight_layout(rect=[0, 0.13, 1, 0.97])
    fig.savefig(FIGURES_DIR / "fig4_preemption_sensitivity.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGURES_DIR / "fig4_preemption_sensitivity.svg", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    _configure_matplotlib()

    protocol = json.loads((RESULTS_DIR / "protocol.json").read_text(encoding="utf-8"))
    test_pareto = pd.read_csv(RESULTS_DIR / "test_pareto.csv")
    load_df = pd.read_csv(RESULTS_DIR / "test_load_sweep.csv")
    dec_df = pd.read_csv(RESULTS_DIR / "decile_calibration.csv")
    matched_df = pd.read_csv(RESULTS_DIR / "pareto_matched_jct_test.csv")

    plot_fig1_pareto(test_pareto)
    plot_fig2_load_sweep(load_df, protocol["best_catboost_on_validation"])
    plot_fig3_diagnostics(dec_df, matched_df)

    ovh_path = RESULTS_DIR / "preemption_overhead_summary.csv"
    if ovh_path.exists():
        ovh_sum_df = pd.read_csv(ovh_path)
        plot_fig4_preemption_sensitivity(ovh_sum_df)

    print("Saved figures to", FIGURES_DIR)
    print("\n=== MATCHED-JCT TEST SUMMARY (2%, 3%, 5%) ===")
    sub = matched_df[matched_df["target_jct_increase_pct"].isin([2.0, 3.0, 5.0])]
    print(sub.to_string(index=False))


if __name__ == "__main__":
    main()
