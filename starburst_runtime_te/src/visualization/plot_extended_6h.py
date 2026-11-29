"""Generate fig8..fig11 publication-grade plots for 6-hour extended Starburst studies."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import ASSETS_DIR, FIGURES_DIR as FIG_DIR, PROJECT_ROOT as ROOT, RESULTS_DIR  # noqa: E402


def _save_fig(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    png_path = FIG_DIR / f"{stem}.png"
    svg_path = FIG_DIR / f"{stem}.svg"
    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    fig.savefig(svg_path, bbox_inches="tight")
    shutil.copy2(png_path, ASSETS_DIR / f"{stem}.png")
    plt.close(fig)
    print(f"Saved {stem}.png/.svg -> figures & deliverables/assets")


def plot_fig8_micro_profiling() -> None:
    df = pd.read_csv(RESULTS_DIR / "a_micro_profiling_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2))
    fig.suptitle("Module A: Selective VIP 1-Epoch Micro-Profiling (CatBoost-Tweedie Gate)", fontsize=13, fontweight="bold", y=1.01)

    for ax, (trace, title) in zip(axes, [("helios", "(a) Helios Venus (64 Nodes, s=0.911)"), ("philly", "(b) Microsoft Philly (36 Nodes, s=0.913)")]):
        sub = df[(df["trace"] == trace) & (df["err_std"].isin([0.0, 0.13])) & (df["seed"] == 42)]
        q_order = [0, 5, 10, 20, 100]
        labels = ["0%\n(No Prof)", "Top-5%", "Top-10%\n(VIP Gate)", "Top-20%", "100%\n(Full §5.2)"]
        x = np.arange(len(q_order))

        # Plot net savings (after 100% profiling compute cost deduction) at +5% JCT & +2% JCT across overheads
        q0_5 = float(sub[sub["gate_q_pct"] == 0]["pareto_net_5pct"].iloc[0])
        q0_2 = float(sub[sub["gate_q_pct"] == 0]["pareto_net_2pct"].iloc[0])

        for ovh, col, mk, ls in [
            (0.0, "#0F172A", "o", "--"),
            (1.0, "#1D4ED8", "s", "-"),
            (2.0, "#059669", "^", "-"),
            (5.0, "#DC2626", "d", "-"),
        ]:
            y5, y2 = [], []
            for q in q_order:
                if q == 0:
                    y5.append(q0_5)
                    y2.append(q0_2)
                else:
                    row = sub[(sub["gate_q_pct"] == q) & (sub["prof_ovh_min"] == ovh)].iloc[0]
                    y5.append(float(row["pareto_net_5pct"]))
                    y2.append(float(row["pareto_net_2pct"]))
            lbl = "0m upper bound" if ovh == 0.0 else f"{int(ovh)}m causal probe (net)"
            ax.plot(x, y5, color=col, marker=mk, linestyle=ls, linewidth=2.0, markersize=6, label=f"+5% JCT: {lbl}")
            if ovh in (1.0, 5.0):
                ax.plot(x, y2, color=col, marker=mk, linestyle=":", linewidth=1.6, markersize=5, alpha=0.85, label=f"+2% JCT: {lbl}")

        ax.axhline(q0_5, color="#64748B", linestyle=":", linewidth=1.0)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=9)
        ax.set_ylabel("Net Cloud Cost Savings vs. No-Wait (%)", fontsize=10)
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.grid(True, alpha=0.25)
        ax.set_ylim(0, 92 if trace == "helios" else 34)

        if trace == "helios":
            r10_1m = sub[(sub["gate_q_pct"] == 10) & (sub["prof_ovh_min"] == 1.0)].iloc[0]
            r10_2m = sub[(sub["gate_q_pct"] == 10) & (sub["prof_ovh_min"] == 2.0)].iloc[0]
            r20_5m = sub[(sub["gate_q_pct"] == 20) & (sub["prof_ovh_min"] == 5.0)].iloc[0]
            r100_2m = sub[(sub["gate_q_pct"] == 100) & (sub["prof_ovh_min"] == 2.0)].iloc[0]
            r100_5m = sub[(sub["gate_q_pct"] == 100) & (sub["prof_ovh_min"] == 5.0)].iloc[0]
            ax.annotate(
                f"VIP 10% (1m probe):\n{float(r10_1m['pareto_net_5pct']):.1f}% net (+{float(r10_1m['pareto_net_5pct']) - q0_5:.1f} pp)\nonly {float(r10_1m['profiled_pct']):.1f}% jobs, {float(r10_1m['prof_cost_pct_of_nowait']):.1f}% cost",
                xy=(2, float(r10_1m["pareto_net_5pct"])),
                xytext=(1.05, 82.0),
                fontsize=8,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#DBEAFE", edgecolor="#1D4ED8"),
                arrowprops=dict(arrowstyle="->", color="#1D4ED8"),
            )
            ax.annotate(
                f"+2% JCT: VIP 10% @ 2m ({float(r10_2m['pareto_net_2pct']):.1f}%) > 100% ({float(r100_2m['pareto_net_2pct']):.1f}%)\nVIP 20% @ 5m ({float(r20_5m['pareto_net_2pct']):.1f}%) > 100% ({float(r100_5m['pareto_net_2pct']):.1f}%)",
                xy=(3, float(r20_5m["pareto_net_2pct"])),
                xytext=(1.85, 31.0),
                fontsize=7.6,
                bbox=dict(boxstyle="round,pad=0.28", facecolor="#FEE2E2", edgecolor="#DC2626"),
                arrowprops=dict(arrowstyle="->", color="#DC2626"),
            )
        else:
            r10_1m = sub[(sub["gate_q_pct"] == 10) & (sub["prof_ovh_min"] == 1.0)].iloc[0]
            r10_2m = sub[(sub["gate_q_pct"] == 10) & (sub["prof_ovh_min"] == 2.0)].iloc[0]
            ax.annotate(
                f"Philly Top-10% (1m/2m):\n{float(r10_1m['pareto_net_5pct']):.1f}%–{float(r10_2m['pareto_net_5pct']):.1f}% net (+{float(r10_1m['pareto_net_5pct']) - q0_5:.1f}–{float(r10_2m['pareto_net_5pct']) - q0_5:.1f} pp)\nmatches 100% profiling!",
                xy=(2, float(r10_2m["pareto_net_5pct"])),
                xytext=(1.55, 29.0),
                fontsize=8,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#D1FAE5", edgecolor="#059669"),
                arrowprops=dict(arrowstyle="->", color="#059669"),
            )

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="lower center", ncol=3, fontsize=8.2, bbox_to_anchor=(0.5, -0.11), frameon=True)
    fig.tight_layout()
    _save_fig(fig, "fig8_micro_profiling")


def plot_fig9_adaptive_controller() -> None:
    df = pd.read_csv(RESULTS_DIR / "b_adaptive_load_sweep.csv")
    tr = pd.read_csv(RESULTS_DIR / "b_adaptive_trajectory_64n_32n.csv")

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9))
    fig.suptitle("Module B: Causal Online PI Budget Controller vs. Static Validation Calibration", fontsize=13, fontweight="bold", y=1.02)

    h5 = df[(df["trace"] == "helios") & (df["target_pct"] == 5.0)]
    nodes = sorted(h5["cluster_size"].unique())

    styles = [
        ("static_tweedie_5pct", "Static Tweedie (val 64n)", "#2563EB", "--", "o"),
        ("static_star_wait_5pct", "Static Star-Wait (val 64n)", "#D97706", ":", "s"),
        ("adaptive_pi_tweedie_5pct", "Adaptive PI Tweedie (+5%)", "#059669", "-", "^"),
        ("adaptive_pi_sel_tw_5pct", "Adaptive PI Sel-Hybrid (+5%)", "#7C3AED", "-", "D"),
    ]

    # (a) Realized JCT %
    ax = axes[0]
    for pol, lbl, col, ls, mk in styles:
        sub = h5[h5["policy"] == pol].sort_values("cluster_size")
        ax.plot(sub["cluster_size"], sub["jct_increase_pct"], color=col, linestyle=ls, marker=mk, linewidth=2.0, markersize=5.5, label=lbl)
    ax.axhline(5.0, color="#DC2626", linestyle="-.", linewidth=1.3, label="Target JCT Cap (+5%)")
    ax.set_xlabel("Helios Cluster Nodes (Overload 32n -> Underload 96n)")
    ax.set_ylabel("Realized Avg JCT Increase (%)")
    ax.set_title("(a) JCT Cap Tracking Across Cluster Sizes")
    ax.set_xticks(nodes)
    ax.grid(True, alpha=0.25)

    # (b) Cloud Savings %
    ax = axes[1]
    for pol, lbl, col, ls, mk in styles:
        sub = h5[h5["policy"] == pol].sort_values("cluster_size")
        ax.plot(sub["cluster_size"], sub["cost_savings_pct"], color=col, linestyle=ls, marker=mk, linewidth=2.0, markersize=5.5)
    ax.set_xlabel("Helios Cluster Nodes")
    ax.set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    ax.set_title("(b) Cloud Savings: Adaptive Gains at 64-96n")
    ax.set_xticks(nodes)
    ax.grid(True, alpha=0.25)
    ax.annotate("80n: 84.5% / 89.2%\nvs Static 70.7%", xy=(80, 89.2), xytext=(58, 86.0), fontsize=8,
                bbox=dict(boxstyle="round,pad=0.25", facecolor="#D1FAE5", edgecolor="#059669"),
                arrowprops=dict(arrowstyle="->", color="#059669"))

    # (c) Online controller actuation alpha_t trajectory (log scale, 64n vs 32n vs Nonstationary 64n)
    ax = axes[2]
    for (trace_lbl, cs, col, ls) in [
        ("helios", 64, "#059669", "-"),
        ("helios", 32, "#DC2626", "--"),
        ("helios_nonstationary", 64, "#2563EB", "-."),
    ]:
        sub = tr[(tr["trace"] == trace_lbl) & (tr["cluster_size"] == cs)]
        lbl = f"{'Nonstationary' if 'non' in trace_lbl else 'Helios'} {cs}n"
        ax.semilogy(sub["t"], sub["alpha_t"], color=col, linestyle=ls, linewidth=1.9, label=f"{lbl} alpha_t")
    ax.set_xlabel("Simulation Elapsed Time (hours)")
    ax.set_ylabel("Controller Waiting Factor alpha_t (log)")
    ax.set_title("(c) Causal Online PI Actuation Trajectory")
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=7.8, loc="upper right")

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="lower center", ncol=5, fontsize=8.3, bbox_to_anchor=(0.5, -0.09), frameon=True)
    fig.tight_layout()
    _save_fig(fig, "fig9_adaptive_controller")


def plot_fig10_rigor_and_raw_trace() -> None:
    np5 = pd.read_csv(RESULTS_DIR / "c4_nonpreempt_5seed_summary.csv")
    ovh = pd.read_csv(RESULTS_DIR / "c4_gpu_overhead_cross_trace_summary.csv")
    raw5 = pd.read_csv(RESULTS_DIR / "c5_raw_failed_summary.csv")

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9))
    fig.suptitle("Module C: 5-Seed Cross-Trace Stress Tests & Raw Failure-Inclusive Workloads", fontsize=13, fontweight="bold", y=1.02)

    # (a) 5-seed nonpreemptible at +5% JCT env_best (always finite, with SD bars) for Helios & Philly
    ax = axes[0]
    fracs = [0, 25, 50, 75, 100]
    for tname, ls_t, prefix in [("helios", "-", "Helios"), ("philly", "--", "Philly")]:
        for pol, col, mk, pname in [("star_wait", "#D97706", "s", "Star-Wait"), ("selective_hybrid_tweedie", "#059669", "o", "Sel-Hybrid Tweedie")]:
            sub = np5[(np5["trace"] == tname) & (np5["policy"] == pol)].sort_values("nonpreempt_frac")
            ax.errorbar(
                fracs, sub["env_best_5_mean"], yerr=sub["env_best_5_sd"],
                color=col, linestyle=ls_t, marker=mk, linewidth=2.0, capsize=3.5, markersize=5.5,
                label=f"{prefix}: {pname}",
            )
    ax.set_xlabel("Non-Preemptible Job Fraction (%)")
    ax.set_ylabel("Best Sampled Savings <= +5% JCT (%)")
    ax.set_title("(a) 5-Seed Non-Preemptible Robustness")
    ax.set_xticks(fracs)
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=7.6, loc="lower left")

    # (b) Philly GPU-Scaled Overhead (+2% and +5% Pareto)
    ax = axes[1]
    p_ovh = ovh[ovh["trace"] == "philly"]
    regimes = ["ideal_0m", "moderate_2m_1m", "heavy_5m_2m"]
    r_labels = ["Ideal\n(0m)", "Moderate\n(2m+1m/G)", "Heavy\n(5m+2m/G)"]
    x = np.arange(len(regimes))
    tw_5 = float(p_ovh[p_ovh["policy"] == "catboost_tweedie"]["pareto_5pct"].iloc[0])
    tw_2 = float(p_ovh[p_ovh["policy"] == "catboost_tweedie"]["pareto_2pct"].iloc[0])
    ax.axhline(tw_5, color="#2563EB", linestyle="--", linewidth=2.0, label=f"CatBoost-Tweedie 0-preempt (+5%: {tw_5:.1f}%)")
    ax.axhline(tw_2, color="#60A5FA", linestyle=":", linewidth=1.8, label=f"CatBoost-Tweedie 0-preempt (+2%: {tw_2:.1f}%)")
    for pol, col, mk, lbl in [
        ("star_wait", "#D97706", "s", "Star-Wait (+5% JCT)"),
        ("selective_hybrid_tweedie", "#059669", "o", "Sel-Hybrid Tweedie (+5% JCT)"),
        ("selective_hybrid_hist", "#7C3AED", "^", "Sel-Hybrid Hist (+5% JCT)"),
    ]:
        vals = [float(p_ovh[(p_ovh["policy"] == pol) & (p_ovh["ovh_regime"] == r)]["pareto_5pct"].iloc[0]) for r in regimes]
        ax.plot(x, vals, color=col, marker=mk, linewidth=2.0, markersize=6, label=lbl)
    sw_2 = [float(p_ovh[(p_ovh["policy"] == "star_wait") & (p_ovh["ovh_regime"] == r)]["pareto_2pct"].iloc[0]) for r in regimes]
    ax.plot(x, sw_2, color="#D97706", marker="x", linestyle=":", linewidth=1.6, label="Star-Wait (+2% JCT)")
    ax.set_xticks(x)
    ax.set_xticklabels(r_labels, fontsize=9)
    ax.set_ylabel("Cloud Cost Savings vs. No-Wait (%)")
    ax.set_title("(b) Philly 36n Under GPU-Scaled Overhead")
    ax.set_ylim(-1, 29)
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=7.1, loc="upper right", framealpha=0.92)

    # (c) Raw failure-inclusive traces (+5% JCT Pareto)
    ax = axes[2]
    pol_order = ["oracle_compute", "star_wait", "selective_hybrid_tweedie", "catboost_tweedie", "selective_hybrid_hist", "resource_wait"]
    pol_lbls = ["Oracle\n(true)", "Star-Wait", "Sel-Hyb\nTweedie", "CB-\nTweedie", "Sel-Hyb\nHist", "Res-Wait"]
    x2 = np.arange(len(pol_order))
    w = 0.36
    h_vals = [float(raw5[(raw5["trace"] == "helios_raw") & (raw5["policy"] == p)]["pareto_5pct"].iloc[0]) for p in pol_order]
    p_vals = [float(raw5[(raw5["trace"] == "philly_raw") & (raw5["policy"] == p)]["pareto_5pct"].iloc[0]) for p in pol_order]
    b1 = ax.bar(x2 - w / 2, h_vals, width=w, color="#1D4ED8", label="Helios Raw (125k jobs, 44% non-COMP)")
    b2 = ax.bar(x2 + w / 2, p_vals, width=w, color="#059669", label="Philly Raw (112k jobs, 32% non-Pass)")
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, hv + 1.0, f"{hv:.1f}", ha="center", va="bottom", fontsize=7.2)
    ax.set_xticks(x2)
    ax.set_xticklabels(pol_lbls, fontsize=8.2)
    ax.set_ylabel("Cloud Cost Savings at +5% JCT (%)")
    ax.set_title("(c) Failure-Inclusive Raw Traces (+5% JCT)")
    ax.set_ylim(0, 82)
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(fontsize=7.5, loc="upper right")

    fig.tight_layout()
    _save_fig(fig, "fig10_rigor_and_raw_trace")


def plot_fig11_cloud_vm_realism() -> None:
    df = pd.read_csv(RESULTS_DIR / "d_cloud_vm_realism_summary.csv")
    regimes = [
        "continuous_0m",
        "discrete_vm_boot0m",
        "discrete_vm_boot2m",
        "discrete_vm_boot5m",
        "discrete_vm_boot2m_ovh2m1m",
    ]
    r_labels = [
        "Continuous\n(0m boot)",
        "Discrete VM\n(0m boot)",
        "Discrete VM\n+ 2m boot",
        "Discrete VM\n+ 5m boot",
        "Discrete + 2m boot\n+ 2m+1m/G ovh",
    ]
    policies = [
        ("catboost_tweedie", "CatBoost-Tweedie (0 preempt)", "#2563EB"),
        ("selective_hybrid_tweedie", "Selective Hybrid + Tweedie", "#059669"),
        ("selective_hybrid_hist", "Selective Hybrid + Hist (No-AI)", "#7C3AED"),
        ("star_wait", "Star-Wait (No-TE, bài báo)", "#D97706"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.1))
    fig.suptitle("Module D: Impact of Discrete Cloud VM Tiers (1/2/4/8 GPU) & Cold-Start Boot Delay (Helios 64n)", fontsize=12.5, fontweight="bold", y=1.02)

    x = np.arange(len(regimes))
    w = 0.19
    for ax, col_name, ttl in [
        (axes[0], "pareto_2pct", "(a) Matched +2% Avg JCT Savings"),
        (axes[1], "pareto_5pct", "(b) Matched +5% Avg JCT Savings"),
    ]:
        for idx, (pol, lbl, col) in enumerate(policies):
            vals = [float(df[(df["regime"] == r) & (df["policy"] == pol)][col_name].iloc[0]) for r in regimes]
            offset = (idx - 1.5) * w
            bars = ax.bar(x + offset, vals, width=w, color=col, label=lbl)
            for bar in bars:
                hv = bar.get_height()
                ax.text(bar.get_x() + bar.get_width() / 2, hv + 0.7, f"{hv:.1f}", ha="center", va="bottom", fontsize=6.9, rotation=90)
        ax.set_xticks(x)
        ax.set_xticklabels(r_labels, fontsize=8.3)
        ax.set_ylabel("Cloud Cost Savings vs. Regime No-Wait (%)")
        ax.set_title(ttl, fontsize=10.5, fontweight="bold")
        ax.set_ylim(0, 76)
        ax.grid(True, axis="y", alpha=0.25)

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="lower center", ncol=4, fontsize=8.6, bbox_to_anchor=(0.5, -0.07), frameon=True)
    fig.tight_layout()
    _save_fig(fig, "fig11_cloud_vm_realism")


def main() -> None:
    plot_fig8_micro_profiling()
    plot_fig9_adaptive_controller()
    plot_fig10_rigor_and_raw_trace()
    plot_fig11_cloud_vm_realism()


if __name__ == "__main__":
    main()
