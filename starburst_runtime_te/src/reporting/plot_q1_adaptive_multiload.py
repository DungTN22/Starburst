"""Plot fig18_q1_adaptive_multiload.png:
  (a) 5-seed robustness on Helios 64n (33.9% correlated NP + VM+boot+ovh):
      Static Pull vs Adaptive Pull Gate vs Tweedie No-Pull (mean +/- std).
  (b) Multi-load sweep under realistic VM+boot+ovh across Helios (48/64/80 nodes)
      and Philly (28/36/44 nodes) at +2% and +5% JCT.
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(
    r"j:\My Drive\Mạng máy tính - Đại học\Kỳ 1 năm 4 2026\các chuyên đề trong mạng máy tính và truyền thông dữ liệu\starburst_runtime_te"
)
RES_DIR = ROOT / "results"
OUT_DIR = ROOT / "deliverables" / "assets_a4"

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Segoe UI", "DejaVu Sans", "Arial"]


def main() -> None:
    df = pd.read_csv(RES_DIR / "q1_adaptive_multiload_summary.csv")
    df_j = pd.read_csv(RES_DIR / "j_ablation_fair_summary.csv")

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4), dpi=300)
    fig.patch.set_facecolor("white")

    # Panel (a): 5-seed Helios 64n 33.9% NP + VM
    ax = axes[0]
    ms = df[df["suite"] == "multiseed"]
    pol_order = [
        ("pull_tweedie_15m", "Pull + Tweedie (Tĩnh)", "#94A3B8"),
        ("tweedie_no_pull", "Tweedie tắt Pull", "#2563EB"),
        ("adaptive_pull_tweedie_15m", "Adaptive Pull + Tweedie", "#111827"),
    ]
    x = np.arange(2)  # +2%, +5%
    w = 0.24
    for idx, (pol, lbl, col) in enumerate(pol_order):
        sub = ms[ms["policy"] == pol]
        m2, s2 = sub["pareto_2pct"].mean(), sub["pareto_2pct"].std()
        m5, s5 = sub["pareto_5pct"].mean(), sub["pareto_5pct"].std()
        means = [m2, m5]
        stds = [s2 if not np.isnan(s2) else 0.0, s5 if not np.isnan(s5) else 0.0]
        bars = ax.bar(
            x + (idx - 1) * w,
            means,
            w,
            yerr=stds,
            capsize=3.5,
            label=lbl,
            color=col,
            edgecolor="white",
            linewidth=0.8,
            zorder=3,
        )
        for b, m in zip(bars, means):
            ax.text(
                b.get_x() + b.get_width() / 2,
                m + 1.2,
                f"{m:.1f}%",
                ha="center",
                va="bottom",
                fontsize=7.6,
                fontweight="bold",
                color=col if col != "#94A3B8" else "#475569",
            )
    ax.set_xticks(x)
    ax.set_xticklabels(["+2% JCT", "+5% JCT"], fontsize=9.2, fontweight="bold")
    ax.set_ylabel("Tiết kiệm chi phí đám mây (%)", fontsize=9.2)
    ax.set_ylim(0, 74)
    ax.set_title("(a) 5 hạt giống: Helios 64n (33,9% đa GPU không dừng + VM)", fontsize=9.6, fontweight="bold")
    ax.grid(axis="y", ls="--", alpha=0.35, zorder=0)
    ax.legend(loc="upper left", fontsize=7.6, frameon=True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel (b): Multi-load sweep at +2% JCT (VM + 2m boot + 2m+1m/GPU)
    ax2 = axes[1]
    ml = df[df["suite"] == "multiload"]
    core_vm = df[(df["suite"] == "core_vf") & (df["regime"] == "vm_boot2m_ovh2m1m")]
    # Pull 64n & 36n star_wait_ckpt_res from j_ablation_fair_summary.csv
    sw64 = float(df_j[(df_j["trace"] == "helios") & (df_j["regime"] == "vm_boot2m_ovh2m1m") & (df_j["policy"] == "star_wait_ckpt_resume")]["pareto_2pct"].iloc[0])
    sw36 = float(df_j[(df_j["trace"] == "philly") & (df_j["regime"] == "vm_boot2m_ovh2m1m") & (df_j["policy"] == "star_wait_ckpt_resume")]["pareto_2pct"].iloc[0])

    def _get_ml(tr: str, cs: int, pol: str) -> float:
        if (tr == "helios" and cs == 64) or (tr == "philly" and cs == 36):
            if pol == "star_wait_ckpt_res":
                return sw64 if tr == "helios" else sw36
            s = core_vm[(core_vm["trace"] == tr) & (core_vm["policy"] == pol)]
            return float(s["pareto_2pct"].iloc[0])
        s = ml[(ml["trace"] == tr) & (ml["cluster_size"] == cs) & (ml["policy"] == pol)]
        return float(s["pareto_2pct"].iloc[0])

    configs = [
        ("Helios\n48n\n(s=1,22)", "helios", 48),
        ("Helios\n64n\n(s=0,91)", "helios", 64),
        ("Helios\n80n\n(s=0,73)", "helios", 80),
        ("Philly\n28n\n(s=1,17)", "philly", 28),
        ("Philly\n36n\n(s=0,91)", "philly", 36),
        ("Philly\n44n\n(s=0,75)", "philly", 44),
    ]
    x2 = np.arange(len(configs))
    w2 = 0.25
    series = [
        ("star_wait_ckpt_res", "Star-Wait + ckpt-res", "#D97706"),
        ("tweedie_no_pull", "Tweedie tắt Pull", "#2563EB"),
        ("adaptive_pull_tweedie_15m", "Adaptive Pull + Tweedie", "#111827"),
    ]
    for idx, (pol, lbl, col) in enumerate(series):
        vals = [_get_ml(tr, cs, pol) for _, tr, cs in configs]
        ax2.bar(
            x2 + (idx - 1) * w2,
            vals,
            w2,
            label=lbl,
            color=col,
            edgecolor="white",
            linewidth=0.7,
            zorder=3,
        )
    ax2.axvline(2.5, color="#94A3B8", ls=":", lw=1.1)
    ax2.set_xticks(x2)
    ax2.set_xticklabels([c[0] for c in configs], fontsize=7.6)
    ax2.set_ylabel("Tiết kiệm tại +2% JCT (%)", fontsize=9.2)
    ax2.set_ylim(0, 104)
    ax2.set_title("(b) Quét đa mức tải s dưới VM + 2p khởi động + 2p+1p/GPU", fontsize=9.6, fontweight="bold")
    ax2.grid(axis="y", ls="--", alpha=0.35, zorder=0)
    ax2.legend(loc="upper right", fontsize=7.4, frameon=True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout()
    out_path = OUT_DIR / "fig18_q1_adaptive_multiload.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.10)
    plt.close(fig)
    print("Saved:", out_path)


if __name__ == "__main__":
    main()
