"""Plot fig19_q1_sensitivity_and_gpu_testbed.png:
  (a) Sensitivity to min_cloud_age (5-20 min) and stochastic resume failure (0-10% atomic rollback)
      on Helios 64n VM + 2m boot + 2m+1m/GPU.
  (b) Real CUDA GPU Testbed (NVIDIA RTX 2050, PyTorch 2.11+cu128, 40 heavy-tail jobs):
      Cost savings (%) vs JCT increase (%) across No-Wait, Tweedie No-Pull,
      Star-Wait+ckpt-res, and Adaptive Pull+Tweedie (with real 14.5 MB CUDA ckpt handoffs).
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
    df_s = pd.read_csv(RES_DIR / "q1_deep_valfrozen_sensitivity_summary.csv")
    df_g = pd.read_csv(RES_DIR / "q1_live_gpu_testbed_summary.csv")

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.3), dpi=300)
    fig.patch.set_facecolor("white")

    # Panel (a): Resume Failure Tolerance (0%, 2%, 5%, 10%) & min_cloud_age (5-20m)
    ax = axes[0]
    sf = df_s[df_s["suite"] == "sens_fail"].copy()
    sf["fail_pct"] = sf["regime"].str.extract(r"(\d+)").astype(int)
    sf = sf.sort_values("fail_pct")

    ax.plot(sf["fail_pct"], sf["pareto_5pct"], "-o", color="#111827", lw=2.3, ms=6.5, label="Adaptive Pull (+5% JCT)")
    ax.plot(sf["fail_pct"], sf["pareto_2pct"], "-s", color="#0D9488", lw=2.1, ms=6.0, label="Adaptive Pull (+2% JCT)")
    for _, r in sf.iterrows():
        ax.text(r["fail_pct"], r["pareto_5pct"] + 1.3, f"{r['pareto_5pct']:.1f}%", ha="center", fontsize=7.6, fontweight="bold", color="#111827")
        ax.text(r["fail_pct"], r["pareto_2pct"] - 3.6, f"{r['pareto_2pct']:.1f}%", ha="center", fontsize=7.6, fontweight="bold", color="#0D9488")

    # Annotate min_cloud_age sensitivity range cleanly inside an inset box
    sa = df_s[df_s["suite"] == "sens_age"]
    sg = df_s[df_s["suite"] == "sens_guard"]
    box_txt = (
        f"Độ nhạy tham số (Helios 64n VM):\n"
        f"• Tuổi kéo 5–20p: {sa['pareto_2pct'].min():.1f}–{sa['pareto_2pct'].max():.1f}% (+2%)\n"
        f"• Lưới chốt NP (9 cấu hình): {sg['pareto_2pct'].min():.1f}–{sg['pareto_2pct'].max():.1f}% (+2%)\n"
        f"  và {sg['pareto_5pct'].min():.1f}–{sg['pareto_5pct'].max():.1f}% (+5%)"
    )
    ax.text(
        0.04, 0.06, box_txt, transform=ax.transAxes, fontsize=7.5,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F8FAFC", edgecolor="#CBD5E1"),
    )
    ax.set_xlabel("Tỷ lệ lỗi khôi phục checkpoint (rollback nguyên tử, %)", fontsize=9.0)
    ax.set_ylabel("Tiết kiệm chi phí đám mây (%)", fontsize=9.0)
    ax.set_xticks(sf["fail_pct"])
    ax.set_ylim(25, 74)
    ax.set_title("(a) Độ bền trước lỗi khôi phục (0–10%) & Độ nhạy tham số", fontsize=9.5, fontweight="bold")
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(loc="upper right", fontsize=7.8, frameon=True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel (b): Real Live CUDA GPU Testbed (RTX 2050, PyTorch 2.11+cu128)
    ax2 = axes[1]
    pol_meta = [
        ("tweedie_no_pull", "Tweedie\ntắt Pull", "#2563EB"),
        ("star_wait_ckpt_res", "Star-Wait\n+ ckpt-res", "#D97706"),
        ("adaptive_pull_tweedie", "Adaptive Pull\n+ Tweedie", "#111827"),
    ]
    x = np.arange(len(pol_meta))
    w = 0.34
    savs = [float(df_g[df_g["policy"] == p]["cost_savings_pct"].iloc[0]) for p, _, _ in pol_meta]
    jcts = [float(df_g[df_g["policy"] == p]["jct_increase_pct"].iloc[0]) for p, _, _ in pol_meta]
    cols = [c for _, _, c in pol_meta]

    b1 = ax2.bar(x - w / 2, savs, w, color=cols, edgecolor="white", label="Tiết kiệm chi phí (%)", zorder=3)
    b2 = ax2.bar(x + w / 2, jcts, w, color="#94A3B8", edgecolor="white", hatch="//", label="Mức tăng JCT (%)", zorder=3)
    ax2.axhline(0.0, color="#334155", lw=0.9)

    for b, v in zip(b1, savs):
        y_pos = v + 0.8 if v >= 0 else v - 2.3
        ax2.text(b.get_x() + b.get_width() / 2, y_pos, f"{v:+.1f}%", ha="center", fontsize=8.0, fontweight="bold", color="#111827")
    for b, v in zip(b2, jcts):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.8, f"+{v:.1f}%", ha="center", fontsize=7.8, color="#475569")

    ax2.set_xticks(x)
    ax2.set_xticklabels([lbl for _, lbl, _ in pol_meta], fontsize=8.6, fontweight="bold")
    ax2.set_ylabel("Phần trăm so với No-Wait (%)", fontsize=9.0)
    ax2.set_ylim(-6, 25)
    ax2.set_title("(b) Thực nghiệm CUDA GPU thật (RTX 2050, 40 việc PyTorch)", fontsize=9.5, fontweight="bold")
    ax2.grid(axis="y", ls="--", alpha=0.35, zorder=0)
    ax2.legend(loc="upper left", fontsize=7.6, frameon=True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout()
    out_path = OUT_DIR / "fig19_q1_sensitivity_and_gpu_testbed.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.10)
    plt.close(fig)
    print("Saved:", out_path)


if __name__ == "__main__":
    main()
