"""Generate large, readable A4-portrait report figures into deliverables/assets_a4/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import ASSETS_A4_DIR as ASSETS_A4, OVERLAYS_ROOT, PROJECT_ROOT as ROOT, RESULTS_DIR  # noqa: E402

POLICY_STYLES = {
    "oracle_compute": {"label": "Oracle Compute-Wait", "color": "#111827", "ls": "-", "lw": 2.5, "marker": "o", "ms": 4.8, "zorder": 9},
    "gaussian_e50": {"label": "Gaussian e=50% (App. A.6)", "color": "#6b7280", "ls": "--", "lw": 1.9, "marker": None, "ms": 0, "zorder": 6},
    "gaussian_e100": {"label": "Gaussian e=100% (App. A.6)", "color": "#9ca3af", "ls": "--", "lw": 1.8, "marker": "^", "ms": 4.2, "zorder": 5},
    "hybrid_star_tweedie": {"label": "Hybrid Star-Wait + Tweedie", "color": "#047857", "ls": "-", "lw": 2.5, "marker": "P", "ms": 5.6, "zorder": 8},
    "hybrid_star_cb": {"label": "Hybrid Star-Wait + CatBoost-Q80", "color": "#4f46e5", "ls": "-", "lw": 2.2, "marker": "X", "ms": 5.2, "zorder": 7},
    "hybrid_star_hist": {"label": "Hybrid Star-Wait + Hist-Mean (No-AI)", "color": "#ea580c", "ls": "-", "lw": 2.3, "marker": "D", "ms": 4.8, "zorder": 8},
    "star_wait": {"label": "Star-Wait (No-TE, thu hồi)", "color": "#d97706", "ls": ":", "lw": 2.4, "marker": "*", "ms": 7.0, "zorder": 7},
    "catboost_tweedie": {"label": "Compute-Wait + CatBoost-Tweedie", "color": "#059669", "ls": "-", "lw": 2.4, "marker": "p", "ms": 5.0, "zorder": 7},
    "catboost_log": {"label": "Compute-Wait + CatBoost-Log", "color": "#2563eb", "ls": "-", "lw": 2.0, "marker": "s", "ms": 4.2, "zorder": 6},
    "catboost_q80": {"label": "Compute-Wait + CatBoost-Q80", "color": "#7c3aed", "ls": "-", "lw": 1.9, "marker": "v", "ms": 4.2, "zorder": 5},
    "hist_mean": {"label": "Compute-Wait + Hist-Mean (No-AI)", "color": "#dc2626", "ls": "-", "lw": 2.1, "marker": "h", "ms": 4.5, "zorder": 6},
    "hist_median": {"label": "Compute-Wait + Hist-Median (No-AI)", "color": "#db2777", "ls": "-.", "lw": 1.8, "marker": "x", "ms": 4.5, "zorder": 5},
    "resource_wait": {"label": "Resource-Wait (No-TE)", "color": "#0891b2", "ls": "-.", "lw": 1.9, "marker": "d", "ms": 4.2, "zorder": 5},
    "constant_wait": {"label": "Constant-Wait", "color": "#78716c", "ls": ":", "lw": 1.7, "marker": None, "ms": 0, "zorder": 4},
}


def _configure_matplotlib() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.5,
            "axes.titlesize": 12.0,
            "axes.titleweight": "bold",
            "axes.labelsize": 11.0,
            "legend.fontsize": 9.2,
            "xtick.labelsize": 9.8,
            "ytick.labelsize": 9.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.dpi": 150,
        }
    )


def _save_fig(fig: plt.Figure, filename: str) -> None:
    ASSETS_A4.mkdir(parents=True, exist_ok=True)
    out = ASSETS_A4 / filename
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    with Image.open(out) as im:
        print(f"Saved {filename:38s} {im.size[0]:4d}x{im.size[1]:4d} ratio={im.size[0]/im.size[1]:.2f}")


def _pil_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        [r"C:\Windows\Fonts\timesbd.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\DejaVuSans-Bold.ttf"]
        if bold
        else [r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\DejaVuSans.ttf"]
    )
    # Prefer Arial / Segoe UI / DejaVu Sans for crisp chart typography matching matplotlib
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\DejaVuSans-Bold.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\DejaVuSans.ttf"]
    )
    for fp in candidates:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size=size)
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# PART A: Chapter 1 & Chapter 3 Conceptual Diagrams
# ---------------------------------------------------------------------------

def plot_ch1_hol_timeline() -> None:
    fig, axes = plt.subplots(3, 1, figsize=(8.6, 6.8), sharex=True, gridspec_kw={"hspace": 0.44})
    fig.suptitle("Minh họa hiện tượng tắc đầu hàng (HoL) trên cụm 8 GPU với 6 đơn hàng", fontsize=12.5, fontweight="bold", y=0.98)

    colors = {
        "A1": "#64748B",
        "A2": "#94A3B8",
        "B": "#DC2626",
        "B_cloud": "#EF4444",
        "C": "#2563EB",
        "D": "#059669",
        "E": "#7C3AED",
    }

    def draw_block(ax, start_m: float, dur_m: float, g0: int, ngpu: int, label: str, col: str, hatch: str | None = None, edge: str = "#0F172A"):
        rect = FancyBboxPatch(
            (start_m, g0),
            dur_m,
            ngpu,
            boxstyle="round,pad=0.04,rounding_size=0.15",
            facecolor=col,
            edgecolor=edge,
            linewidth=1.1,
            alpha=0.88,
            hatch=hatch,
        )
        ax.add_patch(rect)
        ax.text(start_m + dur_m / 2.0, g0 + ngpu / 2.0, label, ha="center", va="center", color="white", fontsize=8.8, fontweight="bold")

    # Common cluster window: plot t = 0..24m clearly (annotate B continues to t=61 or t=70)
    scenarios = [
        "(a) Đẩy ngay không chờ (No-Wait): B bị đẩy ngay ra đám mây lúc t=1 phút (tốn 8 GPU-giờ)",
        "(b) Hàng đợi FIFO chặt: B kẹt đầu hàng -> 2 GPU trống [6..10p] bỏ phí, chặn C, D, E (tắc HoL)",
        "(c) Lập lịch vượt hàng (Out-of-Order): C lấp ngay khe 2 GPU trống [6..10p], không làm chậm B",
    ]
    for ax, title in zip(axes, scenarios):
        ax.set_xlim(0, 22)
        ax.set_ylim(0, 8.9)
        ax.set_yticks([0, 2, 4, 6, 8])
        ax.set_ylabel("GPU cụm nhà", fontsize=9.8)
        ax.set_title(title, fontsize=10.2, loc="left", pad=6)
        ax.grid(True, axis="x", linestyle="--", alpha=0.3)
        # Base jobs A1 (GPU 0..6, t=0..10) and A2 (GPU 6..8, t=0..6)
        draw_block(ax, 0, 10, 0, 6, "A1 (6 GPU, 0–10p)", colors["A1"])
        draw_block(ax, 0, 6, 6, 2, "A2 (2G)", colors["A2"])
        ax.axvline(6, color="#475569", linestyle=":", linewidth=0.9)
        ax.axvline(10, color="#475569", linestyle=":", linewidth=0.9)

    # Panel (a): No-Wait -> B pushed to cloud at t=1; C (6..10), D & E run at 10..14!
    ax = axes[0]
    ax.annotate("Đơn B (8 GPU, 60p) nộp tại t=1p\n-> Đẩy ngay ra ĐÁM MÂY (tốn 8 GPU-giờ)", xy=(1.2, 8.15), xytext=(10.8, 4.9),
                fontsize=8.4, fontweight="bold", color="#991B1B",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#FEE2E2", edgecolor="#DC2626"),
                arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.4, connectionstyle="arc3,rad=0.06"))
    draw_block(ax, 6, 4, 6, 2, "C (4p)", colors["C"])
    draw_block(ax, 10, 4, 0, 2, "D (4p)", colors["D"])
    draw_block(ax, 10, 4, 2, 2, "E (4p)", colors["E"])

    # Panel (b): FIFO
    ax = axes[1]
    idle = FancyBboxPatch((6, 6), 4, 2, boxstyle="square,pad=0", facecolor="#FEF3C7", edgecolor="#D97706", linestyle="--", linewidth=1.3, hatch="///")
    ax.add_patch(idle)
    ax.text(8.0, 7.0, "TRỐNG BỎ PHÍ\n(Chặn C, D, E)", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#92400E")
    draw_block(ax, 10, 11.7, 0, 8, "Đơn B chờ tới t=10p mới chạy (10–70p)\nC, D, E bị chặn đứng đợi theo sau", colors["B"])

    # Panel (c): OO
    ax = axes[2]
    draw_block(ax, 6, 4, 6, 2, "C lấp khe!", colors["C"])
    draw_block(ax, 10, 11.7, 0, 8, "Đơn B vẫn chạy đúng t=10p (0 trễ) -> xong t=70p\nC đã xong trước tại t=10p!", colors["B"])
    ax.annotate("C xong ở t=10p\n(JCT=8p thay vì 72p)", xy=(8.0, 7.9), xytext=(12.2, 6.2),
                fontsize=8.2, fontweight="bold", color="#1E40AF",
                bbox=dict(boxstyle="round,pad=0.25", facecolor="#DBEAFE", edgecolor="#2563EB"),
                arrowprops=dict(arrowstyle="->", color="#2563EB", lw=1.2))
    axes[2].set_xlabel("Trục thời gian mô phỏng (phút) — B lớn kết thúc lúc 70p được thu gọn mép phải để phóng đại vùng tắc [0–22p]", fontsize=9.8)

    _save_fig(fig, "fig1_1_hol_timeline.png")


def _draw_box(ax, x, y, w, h, text, fc="#EFF6FF", ec="#1D4ED8", tc="#0F172A", fs=9.2, bold=True):
    box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.18", facecolor=fc, edgecolor=ec, linewidth=1.5)
    ax.add_patch(box)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc, fontweight="bold" if bold else "normal")


def _draw_arrow(ax, p1, p2, label="", color="#334155", rad=0.0, lpos=(0, 0), fs=8.4):
    arr = FancyArrowPatch(p1, p2, connectionstyle=f"arc3,rad={rad}", arrowstyle="-|>,head_length=6,head_width=3.5", color=color, linewidth=1.5)
    ax.add_patch(arr)
    if label:
        mx = (p1[0] + p2[0]) / 2 + lpos[0]
        my = (p1[1] + p2[1]) / 2 + lpos[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=fs, color=color, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.88))


def plot_ch1_hybrid_architecture() -> None:
    fig, ax = plt.subplots(figsize=(10.6, 6.2))
    ax.set_xlim(0, 13.0)
    ax.set_ylim(0, 7.6)
    ax.axis("off")
    ax.set_title("Kiến trúc lập lịch đám mây lai Starburst và vị trí hai khoảng trống thực tiễn", fontsize=12.5, fontweight="bold", pad=10)

    _draw_box(ax, 0.25, 4.65, 2.45, 1.55, "Công việc mới j\nNộp tại t_sub(j)\nNhu cầu GPU / CPU (r_jk)", fc="#F8FAFC", ec="#475569", fs=8.1)
    _draw_box(ax, 3.55, 4.65, 2.75, 1.55, "Cụm nội bộ (M nút)\nĐủ GPU rảnh ngay?", fc="#DBEAFE", ec="#1D4ED8", fs=9.2)
    _draw_box(ax, 7.35, 5.55, 2.85, 1.25, "Chạy tại cụm nội bộ\n(Chi phí cloud = 0)", fc="#DCFCE7", ec="#15803D", fs=9.0)

    _draw_box(ax, 3.45, 1.95, 2.95, 1.75, "Hàng đợi chờ có hạn\nLập lịch vượt hàng (OO)\nHạn chờ tối đa w*(j)", fc="#EEF2FF", ec="#4338CA", fs=8.8)
    _draw_box(ax, 7.25, 1.95, 2.75, 1.75, "Đám mây công cộng\nThuê theo đơn giá c_j\nPhát sinh hóa đơn c_j·τ", fc="#FEF3C7", ec="#B45309", fs=8.8)
    _draw_box(ax, 10.45, 1.95, 2.35, 1.75, "Star-Wait (No-TE)\nThăm dò T_max = 15p\n>15p: Thu hồi về nhà\nvới hạn chờ w2(j)", fc="#FFEDD5", ec="#C2410C", fs=8.4)

    _draw_box(ax, 0.25, 1.95, 2.55, 1.75, "KHOẢNG TRỐNG 1\nTính w*(j) cần t_hat_j\nHồi quy thường bị\nhiệu ứng co đuôi!", fc="#FEE2E2", ec="#DC2626", tc="#991B1B", fs=8.4)
    _draw_box(ax, 6.80, 0.05, 6.05, 1.35, "KHOẢNG TRỐNG 2\nNhiều công việc không tạm dừng được &\nphụ trội lưu trạng thái theo GPU -> Star-Wait suy yếu", fc="#FEF2F2", ec="#B91C1C", tc="#991B1B", fs=8.0)

    _draw_arrow(ax, (2.7, 5.42), (3.55, 5.42))
    _draw_arrow(ax, (6.3, 5.75), (7.35, 6.18), label="Đủ chỗ", color="#15803D", lpos=(-0.15, 0.32))
    _draw_arrow(ax, (4.92, 4.65), (4.92, 3.70), label="Thiếu chỗ", color="#4338CA", lpos=(-0.72, 0.0))
    _draw_arrow(ax, (6.4, 3.05), (7.25, 3.05), label="Hết w*(j)", color="#B45309", lpos=(0.0, 0.30))
    _draw_arrow(ax, (6.3, 3.70), (8.75, 5.55), label="Trống chỗ kịp lúc", color="#15803D", rad=-0.22, lpos=(0.45, -0.10))
    _draw_arrow(ax, (10.0, 2.82), (10.45, 2.82))
    _draw_arrow(ax, (10.45, 2.18), (6.4, 2.18), label="Thu hồi vòng 2", color="#C2410C", rad=-0.14, lpos=(0.0, -0.34))
    _draw_arrow(ax, (2.8, 2.82), (3.45, 2.82), color="#DC2626")

    _save_fig(fig, "fig1_2_hybrid_architecture.png")


def plot_ch3_method_pipeline() -> None:
    fig, ax = plt.subplots(figsize=(11.4, 6.6))
    ax.set_xlim(0, 13.6)
    ax.set_ylim(0, 8.0)
    ax.axis("off")
    ax.set_title("Quy trình đề xuất: Dự báo bảo toàn đuôi, Cổng lọc VIP và Bốn mô-đun mở rộng", fontsize=12.4, fontweight="bold", pad=10)

    _draw_box(ax, 0.25, 4.7, 2.95, 2.55,
              "1. Đặc trưng nhân quả\n(Chống rò rỉ tương lai)\n\nMin-heap theo t_finish\nChỉ dùng đơn xong < t_sub\nTách 3 tập theo thời gian",
              fc="#F1F5F9", ec="#334155", fs=8.5)
    _draw_box(ax, 3.65, 4.7, 3.05, 2.55,
              "2. Dự báo bảo toàn đuôi\n(Khắc phục Khoảng trống 1)\n\nCatBoost-Tweedie (1,5/1,7)\nHướng kỳ vọng E[t | x]\nHiệu chỉnh lũy thừa t_hat^γ",
              fc="#DCFCE7", ec="#059669", fs=8.5)
    _draw_box(ax, 7.15, 4.7, 2.95, 2.55,
              "3. Cổng lọc chi phí VIP\n(Khắc phục Khoảng trống 2)\n\nĐóng băng ngưỡng τ_q\n(tốp 10%) từ tập kiểm định\nChặn tắc 90% đơn nhỏ",
              fc="#DBEAFE", ec="#1D4ED8", fs=8.5)
    _draw_box(ax, 10.55, 4.7, 2.85, 2.55,
              "4. Lập lịch lai chọn lọc\n\nTốp 10%: Chờ vòng 1 w1(j)\n90% nhỏ: Star-Wait 15p\nGiảm ~87% lượt thu hồi\n(Hoặc Tweedie: 0 thu hồi)",
              fc="#FEF3C7", ec="#D97706", fs=8.4)

    _draw_arrow(ax, (3.20, 5.95), (3.65, 5.95), color="#0F172A")
    _draw_arrow(ax, (6.70, 5.95), (7.15, 5.95), color="#059669")
    _draw_arrow(ax, (10.10, 5.95), (10.55, 5.95), color="#1D4ED8")

    ax.text(6.8, 3.92, "BỐN MÔ-ĐUN KIỂM CHỨNG VÀ MỞ RỘNG TRÊN CÙNG LUỒNG MÔ PHỎNG THỐNG NHẤT",
            ha="center", va="center", fontsize=9.6, fontweight="bold", color="#1E293B")

    mods = [
        (0.25, 2.95, "#EFF6FF", "#2563EB", "Mô-đun A\nĐo thử 1-epoch VIP\n\nChỉ đo tốp 10% công việc\nTrừ 100% phí đo vào ròng\n58,2% / 75,0% trên Helios"),
        (3.65, 3.05, "#F5F3FF", "#6D28D9", "Mô-đun B\nĐiều khiển PI trực tuyến\n\nCập nhật α_t theo cửa sổ\n150 đơn đã xong nhân quả\n+13,8 đ% ở cụm nhẹ 80n"),
        (7.15, 2.95, "#ECFDF5", "#047857", "Mô-đun C\nNăm kiểm toán C1–C5\n\nCPU, lọc C2, đủ 15p đầu,\n5 hạt giống không dừng,\ntập thô 125k/112k đơn lỗi"),
        (10.55, 2.85, "#FFF7ED", "#C2410C", "Mô-đun D\nGói VM & khởi động\n\nBậc 1/2/4/8 GPU rời rạc\nTrễ khởi động 2–5 phút\n+ phụ trội thu hồi thực tế"),
    ]
    for mx, mw, mfc, mec, mtxt in mods:
        _draw_box(ax, mx, 0.45, mw, 2.8, mtxt, fc=mfc, ec=mec, fs=8.3)
        _draw_arrow(ax, (mx + mw / 2, 4.7), (mx + mw / 2, 3.25), color=mec)

    _save_fig(fig, "fig3_1_method_pipeline.png")


# ---------------------------------------------------------------------------
# PART B: Chapter 2 Enlarged Reproduction Overlays (All Figs 7-16, NO "local")
# ---------------------------------------------------------------------------

def _load_overlay(name: str) -> Image.Image:
    p = OVERLAYS_ROOT / name / "overlay.png"
    if not p.exists():
        raise FileNotFoundError(f"Missing overlay: {p}")
    return Image.open(p).convert("RGB")


def _crop_and_strip(name: str) -> tuple[Image.Image, Image.Image | list[Image.Image]]:
    """Strip English top title and English bottom footer. Return (legend_img, panels)."""
    im = _load_overlay(name)
    w, h = im.size
    arr = np.array(im)
    if (w, h) == (6000, 1200):
        # Legend row ~135..245; panels ~258..1085; x splits detected dynamically around plot gaps
        leg_sub = arr[135:245]
        nw_c = (leg_sub < 248).any(axis=(0, 2))
        lc = np.where(nw_c)[0]
        leg = im.crop((max(0, int(lc[0]) - 20), 135, min(w, int(lc[-1]) + 20), 245))

        psub = arr[258:1080]
        nw_pc = (psub < 248).any(axis=(0, 2))
        pc = np.where(nw_pc)[0]
        cgaps = np.where(np.diff(pc) > 60)[0]
        splits = [0] + [int((pc[g] + pc[g + 1]) // 2) for g in cgaps] + [w]
        panels = [im.crop((splits[i], 258, splits[i + 1], 1080)) for i in range(len(splits) - 1)]
        return leg, panels
    elif (w, h) == (3000, 1200):
        leg_sub = arr[135:245]
        nw_c = (leg_sub < 248).any(axis=(0, 2))
        lc = np.where(nw_c)[0]
        leg = im.crop((max(0, int(lc[0]) - 20), 135, min(w, int(lc[-1]) + 20), 245))
        panels = im.crop((0, 255, w, 1080))
        return leg, panels
    elif (w, h) == (2100, 1380):
        leg_sub = arr[150:320]
        nw_c = (leg_sub < 248).any(axis=(0, 2))
        lc = np.where(nw_c)[0]
        lr = np.where((leg_sub < 248).any(axis=(1, 2)))[0]
        leg = im.crop((max(0, int(lc[0]) - 20), 150 + max(0, int(lr[0]) - 8), min(w, int(lc[-1]) + 20), 150 + int(lr[-1]) + 8))
        panel = im.crop((40, 388, w - 10, 1195))
        return leg, panel
    else:
        raise ValueError(f"Unexpected overlay size {im.size} for {name}")


def _paste_center(canvas: Image.Image, img: Image.Image, y: int, target_w: int | None = None, x0: int = 0, box_w: int | None = None) -> int:
    if target_w is not None and img.width != target_w:
        nh = int(round(img.height * (target_w / img.width)))
        img = img.resize((target_w, nh), Image.Resampling.LANCZOS)
    bw = box_w if box_w is not None else canvas.width
    px = x0 + (bw - img.width) // 2
    canvas.paste(img, (px, y))
    return y + img.height


def _draw_vn_header_footer(canvas: Image.Image, title: str | None = None, footer: str = "Nét liền / chấm: Mô phỏng tái lập   |   Nét đứt: Dữ liệu vector từ PDF bài báo gốc") -> None:
    draw = ImageDraw.Draw(canvas)
    f_foot = _pil_font(34, bold=False)
    tw, th = draw.textbbox((0, 0), footer, font=f_foot)[2:]
    draw.text(((canvas.width - tw) // 2, canvas.height - th - 26), footer, fill=(51, 65, 85), font=f_foot)
    if title:
        f_tit = _pil_font(42, bold=True)
        tw2, _ = draw.textbbox((0, 0), title, font=f_tit)[2:]
        draw.text(((canvas.width - tw2) // 2, 22), title, fill=(15, 23, 42), font=f_tit)


def build_ch2_overlays() -> None:
    ASSETS_A4.mkdir(parents=True, exist_ok=True)
    f_sub = _pil_font(38, bold=True)

    # 1 & 2: Fig 7 Helios & Philly as 2x2 grids
    for stem, oname, label in [
        ("fig2_1_repro_fig7_helios.png", "fig07_helios", "Đối chiếu Hình 7 (Helios Venus, 160 cấu hình, 170.384 công việc)"),
        ("fig2_2_repro_fig7_philly.png", "fig07_philly", "Đối chiếu Hình 7 (Microsoft Philly, 32 mức nút × 5 chính sách)"),
    ]:
        leg, panels = _crop_and_strip(oname)
        assert isinstance(panels, list) and len(panels) == 4
        # Make each panel target width 1480 -> canvas width = 3040
        pw = 1480
        resized = [p.resize((pw, int(round(p.height * pw / p.width))), Image.Resampling.LANCZOS) for p in panels]
        rh1 = max(resized[0].height, resized[1].height)
        rh2 = max(resized[2].height, resized[3].height)
        leg_s = leg.resize((min(2800, int(leg.width * 1.15)), int(round(leg.height * min(2800, int(leg.width * 1.15)) / leg.width))), Image.Resampling.LANCZOS)
        cw = 3040
        ch = 95 + leg_s.height + 24 + rh1 + 32 + rh2 + 95
        canvas = Image.new("RGB", (cw, ch), "white")
        _draw_vn_header_footer(canvas, title=label)
        y = _paste_center(canvas, leg_s, 95)
        y += 24
        canvas.paste(resized[0], (30, y))
        canvas.paste(resized[1], (30 + pw + 20, y))
        y += rh1 + 32
        canvas.paste(resized[2], (30, y))
        canvas.paste(resized[3], (30 + pw + 20, y))
        out = ASSETS_A4 / stem
        canvas.save(out, dpi=(300, 300))
        print(f"Saved {stem:38s} {cw:4d}x{ch:4d} ratio={cw/ch:.2f}")

    # 3 & 6 & 8: Stack top-bottom (2x1) from 2100x1380 overlays compactly (ratio ~ 1.22)
    def save_2x1_pairs(stem: str, title: str, top_name: str, top_lbl: str, bot_name: str, bot_lbl: str, shared_legend: bool) -> None:
        leg_t, pan_t = _crop_and_strip(top_name)
        leg_b, pan_b = _crop_and_strip(bot_name)
        assert isinstance(pan_t, Image.Image) and isinstance(pan_b, Image.Image)
        cw = 2640
        pw = 2500
        # Slight vertical trim inside cropped plot while keeping full axes crisp
        pt = pan_t.resize((pw, int(round(pan_t.height * pw / pan_t.width * 0.90))), Image.Resampling.LANCZOS)
        pb = pan_b.resize((pw, int(round(pan_b.height * pw / pan_b.width * 0.90))), Image.Resampling.LANCZOS)
        lt_s = leg_t.resize((int(leg_t.width * 1.15), int(leg_t.height * 1.10)), Image.Resampling.LANCZOS)
        lb_s = leg_b.resize((int(leg_b.width * 1.15), int(leg_b.height * 1.10)), Image.Resampling.LANCZOS)

        if shared_legend:
            ch = 82 + 48 + lt_s.height + 10 + pt.height + 36 + 48 + 10 + pb.height + 76
        else:
            ch = 82 + 48 + lt_s.height + 10 + pt.height + 36 + 48 + lb_s.height + 10 + pb.height + 76
        canvas = Image.new("RGB", (cw, ch), "white")
        _draw_vn_header_footer(canvas, title=title)
        draw = ImageDraw.Draw(canvas)

        y = 82
        tw1 = draw.textbbox((0, 0), top_lbl, font=f_sub)[2]
        draw.text(((cw - tw1) // 2, y), top_lbl, fill=(30, 41, 59), font=f_sub)
        y += 48
        y = _paste_center(canvas, lt_s, y) + 10
        y = _paste_center(canvas, pt, y) + 18
        draw.line([(50, y), (cw - 50, y)], fill=(203, 213, 225), width=3)
        y += 18
        tw2 = draw.textbbox((0, 0), bot_lbl, font=f_sub)[2]
        draw.text(((cw - tw2) // 2, y), bot_lbl, fill=(30, 41, 59), font=f_sub)
        y += 48
        if not shared_legend:
            y = _paste_center(canvas, lb_s, y) + 10
        else:
            y += 10
        y = _paste_center(canvas, pb, y)
        out = ASSETS_A4 / stem
        canvas.save(out, dpi=(300, 300))
        print(f"Saved {stem:38s} {cw:4d}x{ch:4d} ratio={cw/ch:.2f}")

    save_2x1_pairs(
        "fig2_3_repro_fig8_pareto.png",
        "Đối chiếu Hình 8: Đường biên đánh đổi Pareto Chi phí — JCT",
        "fig08_helios_fresh", "(a) Helios Venus (73/73 cấu hình, 300.000 việc/lượt)",
        "fig08_philly_fresh", "(b) Microsoft Philly (80/80 cấu hình, 300.000 việc/lượt)",
        shared_legend=True,
    )
    save_2x1_pairs(
        "fig2_6_repro_fig13_budget.png",
        "Đối chiếu Hình 13: Ảnh hưởng của ngân sách thời gian chờ mục tiêu P%",
        "fig13_helios", "(a) Helios Venus (56/56 cấu hình)",
        "fig13_philly", "(b) Microsoft Philly (53/53 cấu hình, 300.000 việc/lượt)",
        shared_legend=True,
    )
    save_2x1_pairs(
        "fig2_8_repro_fig16_sched_binpack.png",
        "Đối chiếu Hình 16: Quy tắc xếp hàng và chiến lược đóng gói tài nguyên",
        "fig16_scheduling", "(a) Quy tắc xếp hàng FCFS / SJF / EDF dưới lập lịch vượt hàng OO",
        "fig16_binpacking", "(b) Chiến lược đóng gói tài nguyên First-Fit so với Best-Fit",
        shared_legend=False,
    )

    # 4 & 5: Stacked composite (3000-wide 2-panel top + 2x 2100 overlays side-by-side bottom)
    def save_top2_bot1x2(stem: str, title: str, top_name: str, top_lbl: str, bl_name: str, bl_lbl: str, br_name: str, br_lbl: str) -> None:
        leg_t, pan_t = _crop_and_strip(top_name)
        leg_l, pan_l = _crop_and_strip(bl_name)
        leg_r, pan_r = _crop_and_strip(br_name)
        assert isinstance(pan_t, Image.Image) and isinstance(pan_l, Image.Image) and isinstance(pan_r, Image.Image)
        cw = 3100
        tw_top = 3000
        leg_t_s = leg_t.resize((int(leg_t.width * 1.1), int(leg_t.height * 1.1)), Image.Resampling.LANCZOS)
        pan_t_s = pan_t.resize((tw_top, int(round(pan_t.height * tw_top / pan_t.width))), Image.Resampling.LANCZOS)
        sub_w = 1480
        ll_s = leg_l.resize((min(1440, leg_l.width), int(round(leg_l.height * min(1440, leg_l.width) / leg_l.width))), Image.Resampling.LANCZOS)
        lr_s = leg_r.resize((min(1440, leg_r.width), int(round(leg_r.height * min(1440, leg_r.width) / leg_r.width))), Image.Resampling.LANCZOS)
        pl_s = pan_l.resize((sub_w, int(round(pan_l.height * sub_w / pan_l.width))), Image.Resampling.LANCZOS)
        pr_s = pan_r.resize((sub_w, int(round(pan_r.height * sub_w / pan_r.width))), Image.Resampling.LANCZOS)

        h_leg_b = max(ll_s.height, lr_s.height)
        h_pan_b = max(pl_s.height, pr_s.height)
        ch = 95 + 56 + leg_t_s.height + 16 + pan_t_s.height + 54 + 56 + h_leg_b + 16 + h_pan_b + 95
        canvas = Image.new("RGB", (cw, ch), "white")
        _draw_vn_header_footer(canvas, title=title)
        draw = ImageDraw.Draw(canvas)

        y = 95
        tw1 = draw.textbbox((0, 0), top_lbl, font=f_sub)[2]
        draw.text(((cw - tw1) // 2, y), top_lbl, fill=(30, 41, 59), font=f_sub)
        y += 56
        y = _paste_center(canvas, leg_t_s, y) + 16
        y = _paste_center(canvas, pan_t_s, y) + 46

        draw.line([(60, y), (cw - 60, y)], fill=(203, 213, 225), width=3)
        y += 18
        for lbl, x0 in ((bl_lbl, 50), (br_lbl, 50 + sub_w + 40)):
            tws = draw.textbbox((0, 0), lbl, font=f_sub)[2]
            draw.text((x0 + (sub_w - tws) // 2, y), lbl, fill=(30, 41, 59), font=f_sub)
        y += 56
        _paste_center(canvas, ll_s, y, x0=50, box_w=sub_w)
        _paste_center(canvas, lr_s, y, x0=50 + sub_w + 40, box_w=sub_w)
        y += h_leg_b + 16
        canvas.paste(pl_s, (50, y))
        canvas.paste(pr_s, (50 + sub_w + 40, y))
        out = ASSETS_A4 / stem
        canvas.save(out, dpi=(300, 300))
        print(f"Saved {stem:38s} {cw:4d}x{ch:4d} ratio={cw/ch:.2f}")

    save_top2_bot1x2(
        "fig2_4_repro_fig9_10_waiting.png",
        "Đối chiếu Hình 9 và Hình 10: Các chính sách chờ và đường biên đánh đổi",
        "fig09_waiting_policies", "Hình 9 (156 cấu hình): Ảnh hưởng của từng chính sách chờ theo hệ số tải",
        "fig10_waiting_policies", "Hình 10(a) Pareto các chính sách (88 cấu hình)",
        "fig10_oo", "Hình 10(b) Đánh đổi có/không OO (74 cấu hình)",
    )
    save_top2_bot1x2(
        "fig2_5_repro_fig11_12_oo_tail.png",
        "Đối chiếu Hình 11 và Hình 12: Cô lập tác động OO và độ trễ đuôi P90/P99",
        "fig11_oo", "Hình 11 (224 cấu hình, 83.154 việc Philly): Cô lập tác động lập lịch vượt hàng OO",
        "fig12_jct_p90", "Hình 12(a) Độ trễ JCT phân vị P90 (96 cấu hình)",
        "fig12_jct_p99", "Hình 12(b) Độ trễ JCT phân vị P99 (170.384 việc)",
    )

    # 7: Stacked 2x (3000-wide 2-panel) for Fig 14 & Fig 15
    leg14, pan14 = _crop_and_strip("fig14_data_gravity")
    leg15, pan15 = _crop_and_strip("fig15_burstiness")
    assert isinstance(pan14, Image.Image) and isinstance(pan15, Image.Image)
    cw = 3100
    pw_s = 3000
    l14_s = leg14.resize((int(leg14.width * 1.1), int(leg14.height * 1.1)), Image.Resampling.LANCZOS)
    p14_s = pan14.resize((pw_s, int(round(pan14.height * pw_s / pan14.width))), Image.Resampling.LANCZOS)
    l15_s = leg15.resize((int(leg15.width * 1.1), int(leg15.height * 1.1)), Image.Resampling.LANCZOS)
    p15_s = pan15.resize((pw_s, int(round(pan15.height * pw_s / pan15.width))), Image.Resampling.LANCZOS)
    ch = 95 + 56 + l14_s.height + 16 + p14_s.height + 54 + 56 + l15_s.height + 16 + p15_s.height + 95
    canvas = Image.new("RGB", (cw, ch), "white")
    _draw_vn_header_footer(canvas, title="Đối chiếu Hình 14 và Hình 15: Độ bền trước trễ dữ liệu (+15 phút) và độ dồn dập CV")
    draw = ImageDraw.Draw(canvas)
    y = 95
    for lbl, ls, ps, sep in [
        ("Hình 14 (192 cấu hình, 83.154 việc Philly): Độ bền trước trễ di chuyển dữ liệu +15 phút", l14_s, p14_s, True),
        ("Hình 15 (208 cấu hình, 300.000 việc/lượt): Ảnh hưởng độ dồn dập khi đến CV = 1, 2, 4, 8", l15_s, p15_s, False),
    ]:
        tw = draw.textbbox((0, 0), lbl, font=f_sub)[2]
        draw.text(((cw - tw) // 2, y), lbl, fill=(30, 41, 59), font=f_sub)
        y += 56
        y = _paste_center(canvas, ls, y) + 16
        y = _paste_center(canvas, ps, y)
        if sep:
            y += 24
            draw.line([(60, y), (cw - 60, y)], fill=(203, 213, 225), width=3)
            y += 28
    out = ASSETS_A4 / "fig2_7_repro_fig14_15_gravity_burst.png"
    canvas.save(out, dpi=(300, 300))
    print(f"Saved {'fig2_7_repro_fig14_15_gravity_burst.png':38s} {cw:4d}x{ch:4d} ratio={cw/ch:.2f}")


# ---------------------------------------------------------------------------
# PART C: Chapter 4 A4-Proportioned Experimental Plots (Zero "local", large text)
# ---------------------------------------------------------------------------

def _plot_curve(ax, df: pd.DataFrame, pol: str, label: str, color: str, ls: str = "-", lw: float = 2.1, marker: str | None = None, ms: float = 4.6, zorder: int = 5) -> None:
    sub = df[df["policy"] == pol].sort_values("jct_increase_pct")
    if sub.empty:
        return
    x = np.concatenate(([0.0], sub["jct_increase_pct"].to_numpy(dtype=float)))
    y = np.concatenate(([0.0], sub["cost_savings_pct"].to_numpy(dtype=float)))
    order = np.argsort(x)
    x = x[order]
    y = np.maximum.accumulate(y[order])
    ax.plot(x, y, label=label, color=color, linestyle=ls, linewidth=lw, marker=marker, markersize=ms, zorder=zorder, alpha=0.94)


def plot_fig1_pareto(test_pareto: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(8.2, 5.8))
    order = [
        "oracle_compute", "gaussian_e50", "gaussian_e100",
        "hybrid_star_tweedie", "hybrid_star_cb", "hybrid_star_hist", "star_wait",
        "catboost_tweedie", "catboost_log", "catboost_q80",
        "hist_mean", "hist_median", "resource_wait", "constant_wait",
    ]
    for pol in order:
        sub = test_pareto[test_pareto["policy"] == pol].sort_values("jct_increase_pct")
        if sub.empty:
            continue
        st = POLICY_STYLES[pol]
        x = np.concatenate(([0.0], sub["jct_increase_pct"].to_numpy()))
        y = np.concatenate(([0.0], sub["cost_savings_pct"].to_numpy()))
        ax.plot(x, y, label=st["label"], color=st["color"], ls=st["ls"], lw=st["lw"], marker=st["marker"], ms=st["ms"], zorder=st["zorder"], alpha=0.92)

    ax.set_xlim(-0.2, 12.2)
    ax.set_ylim(-1.0, max(50.0, float(test_pareto.loc[test_pareto["jct_increase_pct"] <= 12.5, "cost_savings_pct"].max()) + 4.0))
    ax.set_xlabel("Mức tăng JCT trung bình so với No-Wait (%)")
    ax.set_ylabel("Tiết kiệm chi phí đám mây (%)")
    ax.set_title("Biên Pareto chi phí — JCT trên Helios tập kiểm tra (64 nút, 512 GPU)")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.2)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), frameon=True, framealpha=0.95, ncol=3, fontsize=8.8)
    fig.tight_layout()
    _save_fig(fig, "fig1_pareto_64nodes.png")


def plot_fig2_load_sweep(load_df: pd.DataFrame, best_cb: str) -> None:
    fig = plt.figure(figsize=(9.2, 6.6))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.0, 1.0], hspace=0.44, wspace=0.28)
    axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])]

    nodes = sorted(load_df["cluster_size"].unique())
    load_map = load_df.groupby("cluster_size")["system_load_s"].first().to_dict()
    pols = [
        "oracle_compute", "gaussian_e50", "hybrid_star_tweedie", "hybrid_star_cb",
        "hybrid_star_hist", "star_wait", "catboost_tweedie", best_cb,
        "hist_mean", "hist_median", "resource_wait", "constant_wait",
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

    nw = load_df[load_df["policy"] == "no_wait"].sort_values("cluster_size")
    axes[2].plot(nw["cluster_size"], 100.0 * nw["cluster_utilization"], label="No-Wait", color="#0f172a", ls=":", lw=1.8)

    xtick_labels = [f"{n}\n{load_map[n]:.2f}" for n in nodes]
    for ax in axes:
        ax.set_xticks(nodes)
        ax.set_xticklabels(xtick_labels, fontsize=8.4)
        ax.grid(True, linestyle="--", alpha=0.35)
    axes[0].set_xlabel("Số nút / Tải s")
    axes[1].set_xlabel("Số nút / Tải s")
    axes[2].set_xlabel("Số nút cụm nội bộ (hàng trên) / Hệ số tải s (hàng dưới)")

    axes[0].set_ylabel("Tiết kiệm chi phí (%)")
    axes[0].set_title("(a) Tiết kiệm chi phí đám mây")
    axes[1].set_ylabel("Độ tăng JCT thực đo (%)")
    axes[1].set_title("(b) Độ trễ JCT phụ trội thực đo")
    axes[2].set_ylabel("Hiệu suất GPU nội bộ (%)")
    axes[2].set_title("(c) Mức độ tận dụng GPU cụm nội bộ")

    handles, labels = axes[2].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=True, bbox_to_anchor=(0.5, 0.00), fontsize=8.0)
    fig.suptitle("Quét quy mô cụm Helios (tham số đóng băng từ 64 nút ở +5% JCT)", y=0.98, fontsize=12.0, fontweight="bold")
    _save_fig(fig, "fig2_load_sweep.png")


def plot_fig3_diagnostics(dec_df: pd.DataFrame, matched_df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(8.2, 6.7), gridspec_kw={"hspace": 0.38})

    ax = axes[0]
    true_mean = dec_df["true_mean_min"].to_numpy()
    ax.plot(true_mean, true_mean, color="#111827", ls="-", lw=2.0, label="Lý tưởng (y = x)")
    diag_pols = [
        ("gaussian_e50", "Gaussian e=50% (App. A.6)", "#6b7280", "--", None),
        ("gaussian_e100", "Gaussian e=100% (App. A.6)", "#9ca3af", "--", "^"),
        ("catboost_tweedie", "CatBoost-Tweedie", "#059669", "-", "D"),
        ("catboost_log", "CatBoost-Log", "#2563eb", "-", "s"),
        ("catboost_q80", "CatBoost-Q80", "#7c3aed", "-", "v"),
        ("hist_mean", "Trung bình lịch sử", "#dc2626", "-", "P"),
        ("hist_median", "Trung vị lịch sử", "#db2777", "-.", "x"),
    ]
    for pcol, lbl, col, ls, mk in diag_pols:
        ax.plot(true_mean, dec_df[f"{pcol}_mean_min"], label=lbl, color=col, ls=ls, lw=2.1, marker=mk, ms=4.8)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Thời lượng thật trung bình nhóm phân vị (phút, thang log)")
    ax.set_ylabel("Thời lượng dự báo trung bình (phút)")
    ax.set_title("(a) Hiệu chuẩn theo 10 nhóm phân vị thời lượng (hiệu ứng co đuôi)")
    ax.grid(True, which="both", linestyle="--", alpha=0.3)
    ax.legend(loc="upper left", fontsize=8.8, frameon=True)

    ax2 = axes[1]
    bar_pols = [
        "oracle_compute", "gaussian_e50", "gaussian_e100",
        "hybrid_star_tweedie", "hybrid_star_cb", "hybrid_star_hist", "star_wait",
        "catboost_tweedie", "catboost_log", "catboost_q80",
        "hist_mean", "hist_median", "resource_wait",
    ]
    short_names = {
        "oracle_compute": "Biết thật", "gaussian_e50": "Gauss e50", "gaussian_e100": "Gauss e100",
        "hybrid_star_tweedie": "Lai Tw", "hybrid_star_cb": "Lai Q80", "hybrid_star_hist": "Lai Hist",
        "star_wait": "Star-Wait", "catboost_tweedie": "CB-Tweedie", "catboost_log": "CB-Log",
        "catboost_q80": "CB-Q80", "hist_mean": "TB Lịch sử", "hist_median": "TV Lịch sử", "resource_wait": "Res-Wait",
    }
    m2 = matched_df[matched_df["target_jct_increase_pct"] == 2.0].set_index("policy")["cost_savings_pct"]
    m5 = matched_df[matched_df["target_jct_increase_pct"] == 5.0].set_index("policy")["cost_savings_pct"]
    idx = np.arange(len(bar_pols))
    w = 0.37
    vals2 = [float(m2.get(p, np.nan)) for p in bar_pols]
    vals5 = [float(m5.get(p, np.nan)) for p in bar_pols]
    b1 = ax2.bar(idx - w / 2, vals2, width=w, label="Ngân sách +2% JCT", color="#60a5fa", edgecolor="#1e3a8a", linewidth=0.7)
    b2 = ax2.bar(idx + w / 2, vals5, width=w, label="Ngân sách +5% JCT", color="#2563eb", edgecolor="#1e3a8a", linewidth=0.7)
    for rect in list(b1) + list(b2):
        h = rect.get_height()
        if not np.isnan(h):
            ax2.text(rect.get_x() + rect.get_width() / 2, h + 0.8, f"{h:.1f}", ha="center", va="bottom", fontsize=7.8, rotation=90)
    ax2.set_xticks(idx)
    ax2.set_xticklabels([short_names[p] for p in bar_pols], rotation=28, ha="right", fontsize=9.2)
    ax2.set_ylabel("Tiết kiệm chi phí đám mây (%)")
    ax2.set_title("(b) Tiết kiệm chi phí trên biên Pareto tại +2% và +5% JCT (64 nút)")
    ax2.set_ylim(0, max(vals5) + 12.0)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax2.legend(loc="upper right", frameon=True, fontsize=9.2)
    fig.tight_layout()
    _save_fig(fig, "fig3_real_vs_a6_diagnostics.png")


def plot_fig4_preemption_sensitivity(ovh_sum_df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(8.2, 6.2), sharex=True, gridspec_kw={"hspace": 0.28})
    ovhs = sorted(ovh_sum_df["overhead_min"].unique())
    preempt_pols = ["star_wait", "hybrid_star_tweedie", "hybrid_star_cb", "hybrid_star_hist"]
    static_pols = ["oracle_compute", "catboost_tweedie", "hist_mean", "resource_wait"]

    for ax, t_pct, title in zip(axes, [2.0, 5.0], ["(a) Ngân sách +2% JCT trung bình", "(b) Ngân sách +5% JCT trung bình"]):
        sub_t = ovh_sum_df[ovh_sum_df["target_jct_increase_pct"] == t_pct]
        for sp in static_pols:
            st = POLICY_STYLES[sp]
            val = float(sub_t.loc[sub_t["policy"] == sp, "cost_savings_pct"].iloc[0])
            ax.axhline(val, color=st["color"], ls="--" if sp != "oracle_compute" else "-", lw=1.9, label=f"{st['label']} (0 thu hồi)", alpha=0.85)
        for pp in preempt_pols:
            st = POLICY_STYLES[pp]
            s = sub_t[sub_t["policy"] == pp].sort_values("overhead_min")
            ax.plot(s["overhead_min"], s["cost_savings_pct"], color=st["color"], ls=st["ls"], lw=2.5, marker=st["marker"] or "o", ms=6.2, label=st["label"])
        ax.set_xticks(ovhs)
        ax.set_ylabel("Tiết kiệm chi phí (%)")
        ax.set_title(title)
        ax.grid(True, linestyle="--", alpha=0.35)

    axes[1].set_xlabel("Phụ trội thu hồi / lưu trạng thái cố định mỗi lượt (phút)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=True, bbox_to_anchor=(0.5, 0.00), fontsize=8.1)
    fig.suptitle("Độ nhạy theo phụ trội thu hồi cố định 0–15 phút (Helios, 64 nút)", y=0.98, fontsize=12.0, fontweight="bold")
    _save_fig(fig, "fig4_preemption_sensitivity.png")


def plot_fig5_gap1_mechanism_and_power() -> None:
    pareto = pd.read_csv(RESULTS_DIR / "gap1_mechanism_pareto.csv")
    matched = pd.read_csv(RESULTS_DIR / "gap1_mechanism_matched_jct.csv").set_index("policy")
    proto = json.loads((RESULTS_DIR / "gap1_deep_protocol.json").read_text(encoding="utf-8"))
    g_tw = proto["best_gamma_by_base"]["catboost_tweedie"]
    g_lg = proto["best_gamma_by_base"]["catboost_log"]

    fig, axes = plt.subplots(2, 1, figsize=(8.4, 7.2), sharex=True, gridspec_kw={"hspace": 0.60})

    ax = axes[0]
    mech_specs = [
        ("oracle_compute", "Biết trước thật (t)", "#dc2626", "--", 2.2, "o", 9),
        ("lognormal_unbiased_s1", "Nhiễu nhân không chệch (σ=1, E[t_hat]=t)", "#0284c7", "-", 2.2, "s", 8),
        ("gaussian_e50", "App. A.6 Gaussian (e=50%, E[t_hat]=t)", "#6b7280", "--", 2.0, None, 7),
        ("shrunk_oracle_p05", "Co căn bậc hai t^0,5 (Spearman=1,000)", "#d97706", "-.", 2.1, "^", 6),
        ("shrunk_oracle_p03", "Co lũy thừa t^0,3 (Spearman=1,000)", "#be185d", "-.", 2.1, "v", 6),
        ("shrunk_linear_025", "Co tuyến tính 0,25t + 0,75μ (Spearman=1,000)", "#7c3aed", ":", 2.3, "d", 6),
    ]
    for pol, lbl, col, ls, lw, mk, zo in mech_specs:
        _plot_curve(ax, pareto, pol, lbl, col, ls, lw, mk, 4.6, zo)
    ax.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.2)
    s_ora = float(matched.loc["oracle_compute", "sav_at_5pct_jct"])
    s_ln = float(matched.loc["lognormal_unbiased_s1", "sav_at_5pct_jct"])
    s_lin = float(matched.loc["shrunk_linear_025", "sav_at_5pct_jct"])
    ax.annotate(f"Nhiễu không chệch giữ {s_ln:.1f}% ({100*s_ln/s_ora:.1f}% thật)",
                xy=(5.0, s_ln), xytext=(5.5, 29.0), fontsize=8.8, color="#0369a1", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#7dd3fc", alpha=0.95),
                arrowprops=dict(arrowstyle="->", color="#0284c7", lw=1.2))
    ax.annotate(f"Spearman=1,000 nhưng co đuôi\ntụt còn {s_lin:.1f}% (-{s_ora - s_lin:.1f} đ%)",
                xy=(5.0, s_lin), xytext=(5.5, 45.0), fontsize=8.8, color="#6d28d9", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#c4b5fd", alpha=0.95),
                arrowprops=dict(arrowstyle="->", color="#7c3aed", lw=1.2))
    ax.set_xlim(-0.2, 12.2)
    ax.set_ylim(-1.0, 98.0)
    ax.set_ylabel("Tiết kiệm chi phí (%)")
    ax.set_title("(a) Giải mã cơ chế: Co đuôi so với nhiễu không chệch (Helios 64 nút)")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.10), ncol=2, frameon=True, fontsize=8.0)

    ax2 = axes[1]
    rescue_specs = [
        ("oracle_compute", "Biết trước thật", "#dc2626", "--", 2.2, "o", 8),
        ("catboost_tweedie_pow", f"CatBoost-Tweedie + Lũy thừa (γ={g_tw:.1f})", "#111827", "-", 2.6, "P", 9),
        ("catboost_tweedie", "CatBoost-Tweedie (γ=1,0)", "#0d9488", "--", 2.1, "p", 7),
        ("resource_wait", "Resource-Wait (No-TE)", "#0891b2", "-.", 2.0, "d", 6),
        ("catboost_ln_unc", "CatBoost RMSEWithUncertainty", "#7c3aed", "-", 2.0, "^", 6),
        ("catboost_log", "CatBoost-Log (γ=1,0)", "#2563eb", "--", 1.9, "s", 5),
        ("catboost_log_pow", f"CatBoost-Log + Lũy thừa (γ={g_lg:.1f})", "#1e40af", ":", 2.0, "X", 5),
        ("hist_median", "Trung vị lịch sử (No-AI)", "#db2777", "-.", 1.8, "x", 4),
    ]
    for pol, lbl, col, ls, lw, mk, zo in rescue_specs:
        _plot_curve(ax2, pareto, pol, lbl, col, ls, lw, mk, 4.6, zo)
    ax2.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.2)
    s_tw1 = float(matched.loc["catboost_tweedie", "sav_at_5pct_jct"])
    s_twp = float(matched.loc["catboost_tweedie_pow", "sav_at_5pct_jct"])
    ax2.annotate(f"γ={g_tw:.1f}: {s_twp:.1f}% so với {s_tw1:.1f}% (+5% JCT)\n(+7,6 đ% tại +1% JCT)",
                 xy=(5.0, s_twp), xytext=(5.7, 16.0), fontsize=8.8, color="#065f46", fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0fdf4", edgecolor="#86efac", alpha=0.96),
                 arrowprops=dict(arrowstyle="->", color="#047857", lw=1.2))
    ax2.set_xlim(-0.2, 12.2)
    ax2.set_ylim(-1.0, 98.0)
    ax2.set_xlabel("Mức tăng JCT trung bình so với No-Wait (%)")
    ax2.set_ylabel("Tiết kiệm chi phí (%)")
    ax2.set_title("(b) Hiệu chỉnh lũy thừa (chọn trên tập kiểm định) và biến thể log")
    ax2.grid(True, linestyle="--", alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3, frameon=True, fontsize=7.9)
    fig.tight_layout()
    _save_fig(fig, "fig5_gap1_mechanism_and_power.png")


def plot_fig6_philly_cross_trace() -> None:
    ph_pareto = pd.read_csv(RESULTS_DIR / "philly_pareto_test.csv")
    ph_matched = pd.read_csv(RESULTS_DIR / "philly_matched_jct_test.csv").set_index("policy")
    he_matched = pd.read_csv(RESULTS_DIR / "pareto_matched_jct_test.csv")
    he_m5 = he_matched[he_matched["target_jct_increase_pct"] == 5.0].set_index("policy")

    fig, axes = plt.subplots(2, 1, figsize=(8.4, 8.1), layout="constrained")

    ax = axes[0]
    ph_specs = [
        ("oracle_compute", "Biết trước thật (Compute-Wait)", "#dc2626", "--", 2.2, "o", 8),
        ("gaussian_e50", "App. A.6 Gaussian (e=50%)", "#6b7280", "--", 1.9, None, 7),
        ("catboost_tweedie", "Compute-Wait + CatBoost-Tweedie", "#111827", "-", 2.6, "P", 9),
        ("hist_median", "Compute-Wait + Trung vị lịch sử", "#db2777", "-.", 1.9, "x", 6),
        ("catboost_log", "Compute-Wait + CatBoost-Log", "#2563eb", "-", 1.9, "s", 6),
        ("hist_mean", "Compute-Wait + Trung bình lịch sử", "#7c3aed", "-", 1.9, "h", 5),
        ("selective_hybrid_hist", "Lai chọn lọc (TB lịch sử)", "#ea580c", "-", 2.1, "D", 7),
        ("selective_hybrid_tweedie", "Lai chọn lọc (Tweedie)", "#0d9488", "--", 2.1, "v", 7),
        ("star_wait", "Star-Wait (No-TE, thu hồi)", "#d97706", ":", 2.4, "*", 7),
        ("resource_wait", "Resource-Wait (No-TE)", "#0891b2", "-.", 1.9, "d", 5),
    ]
    for pol, lbl, col, ls, lw, mk, zo in ph_specs:
        _plot_curve(ax, ph_pareto, pol, lbl, col, ls, lw, mk, 4.6, zo)
    ax.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.2)
    ax.set_xlim(-0.2, 12.2)
    ax.set_ylim(-0.5, 36.5)
    ax.set_xlabel("Mức tăng JCT trung bình so với No-Wait (%)")
    ax.set_ylabel("Tiết kiệm chi phí (%)")
    ax.set_title("(a) Biên Pareto trên tập kiểm tra Microsoft Philly (36 nút, s=0,9125)")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=3, frameon=True, fontsize=7.9)

    ax2 = axes[1]
    comp_pols = [
        ("gaussian_e50", "Gauss e50\n(App A.6)"), ("catboost_tweedie", "CatBoost\nTweedie"),
        ("hist_mean", "TB lịch sử\n(No-AI)"), ("catboost_log", "CatBoost\nLog"),
        ("hist_median", "TV lịch sử\n(No-AI)"), ("star_wait", "Star-Wait\n(No-TE)"),
        ("resource_wait", "Res-Wait\n(No-TE)"),
    ]
    he_vals = [float(he_m5.loc[p, "retention_vs_oracle_pct"]) for p, _ in comp_pols]
    ph_vals = [float(ph_matched.loc[p, "oracle_retention_5pct"]) for p, _ in comp_pols]
    idx = np.arange(len(comp_pols))
    w = 0.36
    b1 = ax2.bar(idx - w / 2, he_vals, width=w, label="Helios Venus (64 nút, s=0,911)", color="#2563eb", edgecolor="#1e3a8a")
    b2 = ax2.bar(idx + w / 2, ph_vals, width=w, label="Microsoft Philly (36 nút, s=0,9125)", color="#10b981", edgecolor="#065f46")
    for r in list(b1) + list(b2):
        h = r.get_height()
        ax2.text(r.get_x() + r.get_width() / 2, h + 1.2, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.6)
    ax2.set_xticks(idx)
    ax2.set_xticklabels([lbl for _, lbl in comp_pols], fontsize=9.4)
    ax2.set_ylabel("Tỷ lệ giữ mức Biết trước thật tại +5% JCT (%)")
    ax2.set_title("(b) Khả năng khái quát hóa liên cụm: Tỷ lệ bảo toàn hiệu quả (+5% JCT)")
    ax2.set_ylim(0, 108.0)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax2.legend(loc="upper right", frameon=True, fontsize=9.0)
    ax2.set_ylabel("Bảo toàn hiệu quả (%)")
    _save_fig(fig, "fig6_philly_cross_trace.png")


def plot_fig7_gap2_realistic_preemption() -> None:
    sel_pareto = pd.read_csv(RESULTS_DIR / "gap2_selective_pareto.csv")
    np_sum = pd.read_csv(RESULTS_DIR / "gap2_nonpreemptible_summary.csv")
    ovh_sum = pd.read_csv(RESULTS_DIR / "gap2_gpu_scaled_overhead.csv")
    proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))

    fig = plt.figure(figsize=(9.2, 7.2))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.0, 1.0], hspace=0.78, wspace=0.32)
    ax = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[1, :])

    specs_a = [
        ("oracle_compute", "Biết trước thật", "#111827", "-", 2.2, "o", 9),
        ("star_wait", "Star-Wait (No-TE)", "#d97706", ":", 2.2, "*", 8),
        ("selective_hybrid_tweedie", "Lai chọn lọc + Tweedie", "#047857", "-", 2.3, "P", 8),
        ("hybrid_star_tweedie", "Lai thô + Tweedie", "#10b981", "--", 1.8, "p", 6),
        ("selective_hybrid_hist", "Lai chọn lọc + TB lịch sử", "#ea580c", "-", 2.1, "D", 7),
        ("hybrid_star_hist", "Lai thô + TB lịch sử", "#fb923c", "--", 1.7, "d", 5),
        ("catboost_tweedie", "CB-Tweedie (0 thu hồi)", "#2563eb", "-.", 2.0, "s", 6),
    ]
    for pol, lbl, col, ls, lw, mk, zo in specs_a:
        _plot_curve(ax, sel_pareto, pol, lbl, col, ls, lw, mk, 4.2, zo)
    cfg_tw = proto["best_selective_cfg"]["tweedie"]
    cfg_h = proto["best_selective_cfg"]["hist"]
    ax.text(3.8, 12.0, f"Giảm tỷ lệ giữ chờ:\nTweedie: {cfg_tw['ungated_test_trigger_pct']:.1f}% -> {cfg_tw['test_trigger_pct']:.1f}%\nTB lịch sử: {cfg_h['ungated_test_trigger_pct']:.1f}% -> {cfg_h['test_trigger_pct']:.1f}%",
            fontsize=8.2, bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0fdf4", edgecolor="#86efac"))
    ax.axvline(5.0, color="#94a3b8", linestyle=":", linewidth=1.0)
    ax.set_xlim(-0.2, 11.5)
    ax.set_ylim(-1.0, 94.0)
    ax.set_xlabel("Tăng JCT (%)")
    ax.set_ylabel("Tiết kiệm chi phí (%)")
    ax.set_title("(a) Cổng lọc chi phí tốp 10% (64n)", fontsize=11.0)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper center", bbox_to_anchor=(0.48, -0.18), ncol=2, frameon=True, fontsize=7.6)

    np_styles = [
        ("oracle_compute", "Biết trước thật", "#111827", "-", "o"),
        ("catboost_tweedie", "CB-Tweedie (0 thu hồi)", "#2563EB", "--", "s"),
        ("selective_hybrid_tweedie", "Lai chọn lọc + Tweedie", "#047857", "-", "P"),
        ("selective_hybrid_hist", "Lai chọn lọc + TB LS", "#ea580c", "-", "D"),
        ("star_wait", "Star-Wait (No-TE)", "#d97706", ":", "*"),
    ]
    for pol, lbl, col, ls, mk in np_styles:
        sub = np_sum[np_sum["policy"] == pol].dropna(subset=["sav_at_2pct_jct"])
        grp = sub.groupby("p_nonpreempt")["sav_at_2pct_jct"].agg(["mean", "std"]).reset_index().sort_values("p_nonpreempt")
        x = 100.0 * grp["p_nonpreempt"].to_numpy()
        y = grp["mean"].to_numpy()
        yerr = grp["std"].fillna(0.0).to_numpy()
        ax2.errorbar(x, y, yerr=yerr, label=lbl, color=col, ls=ls, marker=mk, lw=2.2, ms=5.4, capsize=3)
    ax2.annotate("Star-Wait mất biên Pareto +2%\ntừ >=75% (lưới 9,84%, về 0% ở 100%)",
                 xy=(50.0, 23.7), xytext=(28.0, 6.5), fontsize=8.0, color="#b45309", fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color="#d97706", lw=1.1))
    ax2.set_xticks([0, 25, 50, 75, 100])
    ax2.set_xlabel("Tỷ lệ việc không tạm dừng được (%)")
    ax2.set_ylabel("Tiết kiệm ở +2% JCT (%)")
    ax2.set_title("(b) Việc không tạm dừng (+2% JCT)", fontsize=11.0)
    ax2.set_ylim(-2.0, 68.0)
    ax2.grid(True, linestyle="--", alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.52, -0.18), ncol=2, frameon=True, fontsize=7.6)

    reg_order = ["ideal", "moderate_2m_1m", "heavy_5m_2m"]
    reg_labels = {"ideal": "Lý tưởng (0 phút)", "moderate_2m_1m": "Vừa: 2p + 1p/GPU (10p @ 8 GPU)", "heavy_5m_2m": "Nặng: 5p + 2p/GPU (21p @ 8 GPU)"}
    cs_colors = {48: "#dc2626", 64: "#2563eb", 80: "#059669"}
    x_pos = np.arange(len(reg_order))
    for cs in [48, 64, 80]:
        col = cs_colors[cs]
        sw_y = [float(ovh_sum[(ovh_sum["cluster_size"] == cs) & (ovh_sum["regime"] == rg) & (ovh_sum["policy"] == "star_wait")]["sav_at_2pct_jct"].iloc[0]) for rg in reg_order]
        st_y = [float(ovh_sum[(ovh_sum["cluster_size"] == cs) & (ovh_sum["regime"] == rg) & (ovh_sum["policy"] == "selective_hybrid_tweedie")]["sav_at_2pct_jct"].iloc[0]) for rg in reg_order]
        tw_val = float(ovh_sum[(ovh_sum["cluster_size"] == cs) & (ovh_sum["policy"] == "catboost_tweedie")]["sav_at_2pct_jct"].iloc[0])
        ax3.plot(x_pos, st_y, color=col, ls="-", marker="P", lw=2.3, ms=5.8, label=f"{cs} nút: Lai chọn lọc")
        ax3.plot(x_pos, sw_y, color=col, ls=":", marker="*", lw=2.2, ms=6.8, label=f"{cs} nút: Star-Wait")
        ax3.axhline(tw_val, color=col, ls="--", lw=1.5, alpha=0.75, label=f"{cs} nút: CB-Tweedie (0 thu hồi)")
    ax3.set_xticks(x_pos)
    ax3.set_xticklabels([reg_labels[r] for r in reg_order], fontsize=9.4)
    ax3.set_xlabel("Mức phụ trội thu hồi tỷ lệ theo số GPU")
    ax3.set_ylabel("Tiết kiệm ở +2% JCT (%)")
    ax3.set_title("(c) Suy giảm hiệu quả khi phụ trội tăng theo số GPU qua các cụm 48, 64 và 80 nút")
    ax3.set_ylim(-2.0, 99.0)
    ax3.grid(True, linestyle="--", alpha=0.35)
    ax3.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=3, frameon=True, fontsize=8.4)
    _save_fig(fig, "fig7_gap2_realistic_preemption.png")


def plot_fig8_micro_profiling() -> None:
    df = pd.read_csv(RESULTS_DIR / "a_micro_profiling_summary.csv")
    fig, axes = plt.subplots(2, 1, figsize=(8.2, 6.4), gridspec_kw={"hspace": 0.36})
    fig.suptitle("Mô-đun A: Đo thử 1-epoch chọn lọc qua cổng VIP (trừ 100% chi phí đo)", fontsize=11.8, fontweight="bold", y=0.98)

    for ax, (trace, title) in zip(axes, [("helios", "(a) Helios Venus (64 nút, s=0,911)"), ("philly", "(b) Microsoft Philly (36 nút, s=0,9125)")]):
        sub = df[(df["trace"] == trace) & (df["err_std"].isin([0.0, 0.13])) & (df["seed"] == 42)]
        q_order = [0, 5, 10, 20, 100]
        labels = ["0%\n(Không đo)", "Tốp 5%", "Tốp 10%\n(Cổng VIP)", "Tốp 20%", "Đo 100%\n(Gốc §5.2)"]
        x = np.arange(len(q_order))
        q0_5 = float(sub[sub["gate_q_pct"] == 0]["pareto_net_5pct"].iloc[0])
        q0_2 = float(sub[sub["gate_q_pct"] == 0]["pareto_net_2pct"].iloc[0])
        for ovh, col, mk, ls in [(0.0, "#0F172A", "o", "--"), (1.0, "#1D4ED8", "s", "-"), (2.0, "#059669", "^", "-"), (5.0, "#DC2626", "d", "-")]:
            y5, y2 = [], []
            for q in q_order:
                if q == 0:
                    y5.append(q0_5); y2.append(q0_2)
                else:
                    row = sub[(sub["gate_q_pct"] == q) & (sub["prof_ovh_min"] == ovh)].iloc[0]
                    y5.append(float(row["pareto_net_5pct"])); y2.append(float(row["pareto_net_2pct"]))
            lbl = "Đường 0m (không phí đo)" if ovh == 0.0 else f"Đo nhân quả {int(ovh)}m (ròng)"
            ax.plot(x, y5, color=col, marker=mk, linestyle=ls, linewidth=2.2, markersize=6.2, label=f"+5% JCT: {lbl}")
            if ovh in (1.0, 5.0):
                ax.plot(x, y2, color=col, marker=mk, linestyle=":", linewidth=1.8, markersize=5.2, alpha=0.85, label=f"+2% JCT: {lbl}")
        ax.axhline(q0_5, color="#64748B", linestyle=":", linewidth=1.1)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=9.4)
        ax.set_ylabel("Tiết kiệm chi phí ròng (%)")
        ax.set_title(title)
        ax.grid(True, alpha=0.28)
        ax.set_ylim(0, 95 if trace == "helios" else 36)
        if trace == "helios":
            r10_1m = sub[(sub["gate_q_pct"] == 10) & (sub["prof_ovh_min"] == 1.0)].iloc[0]
            r10_2m = sub[(sub["gate_q_pct"] == 10) & (sub["prof_ovh_min"] == 2.0)].iloc[0]
            r20_5m = sub[(sub["gate_q_pct"] == 20) & (sub["prof_ovh_min"] == 5.0)].iloc[0]
            r100_2m = sub[(sub["gate_q_pct"] == 100) & (sub["prof_ovh_min"] == 2.0)].iloc[0]
            r100_5m = sub[(sub["gate_q_pct"] == 100) & (sub["prof_ovh_min"] == 5.0)].iloc[0]
            ax.annotate(f"VIP 10% (1m): {float(r10_1m['pareto_net_5pct']):.1f}% ròng (+{float(r10_1m['pareto_net_5pct'])-q0_5:.1f} đ%)\nChỉ đo {float(r10_1m['profiled_pct']):.2f}% việc, phí {float(r10_1m['prof_cost_pct_of_nowait']):.2f}%",
                        xy=(2, float(r10_1m["pareto_net_5pct"])), xytext=(0.45, 81.0), fontsize=8.4,
                        bbox=dict(boxstyle="round,pad=0.3", facecolor="#DBEAFE", edgecolor="#1D4ED8"),
                        arrowprops=dict(arrowstyle="->", color="#1D4ED8"))
            ax.annotate(f"+2% JCT: VIP 10% @ 2m ({float(r10_2m['pareto_net_2pct']):.1f}%) > 100% ({float(r100_2m['pareto_net_2pct']):.1f}%)\nVIP 20% @ 5m ({float(r20_5m['pareto_net_2pct']):.1f}%) > 100% ({float(r100_5m['pareto_net_2pct']):.1f}%)",
                        xy=(3, float(r20_5m["pareto_net_2pct"])), xytext=(1.4, 24.0), fontsize=8.2,
                        bbox=dict(boxstyle="round,pad=0.28", facecolor="#FEE2E2", edgecolor="#DC2626"),
                        arrowprops=dict(arrowstyle="->", color="#DC2626"))
        else:
            r10_1m = sub[(sub["gate_q_pct"] == 10) & (sub["prof_ovh_min"] == 1.0)].iloc[0]
            r10_2m = sub[(sub["gate_q_pct"] == 10) & (sub["prof_ovh_min"] == 2.0)].iloc[0]
            ax.annotate(f"Philly VIP 10% (1m/2m): {float(r10_1m['pareto_net_5pct']):.1f}%–{float(r10_2m['pareto_net_5pct']):.1f}% ròng\nNgang bằng hoặc vượt đo 100%!",
                        xy=(2, float(r10_2m["pareto_net_5pct"])), xytext=(1.35, 30.0), fontsize=8.4,
                        bbox=dict(boxstyle="round,pad=0.3", facecolor="#D1FAE5", edgecolor="#059669"),
                        arrowprops=dict(arrowstyle="->", color="#059669"))

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=3, fontsize=8.2, bbox_to_anchor=(0.5, 0.00), frameon=True)
    _save_fig(fig, "fig8_micro_profiling.png")


def plot_fig9_adaptive_controller() -> None:
    df = pd.read_csv(RESULTS_DIR / "b_adaptive_load_sweep.csv")
    tr = pd.read_csv(RESULTS_DIR / "b_adaptive_trajectory_64n_32n.csv")

    fig = plt.figure(figsize=(9.0, 6.6))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.0, 1.0], hspace=0.42, wspace=0.28)
    axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])]
    h5 = df[(df["trace"] == "helios") & (df["target_pct"] == 5.0)]
    nodes = sorted(h5["cluster_size"].unique())
    styles = [
        ("static_tweedie_5pct", "Tĩnh Tweedie (chuẩn 64n)", "#2563EB", "--", "o"),
        ("static_star_wait_5pct", "Tĩnh Star-Wait (chuẩn 64n)", "#D97706", ":", "s"),
        ("adaptive_pi_tweedie_5pct", "PI Trực tuyến Tweedie (+5%)", "#059669", "-", "^"),
        ("adaptive_pi_sel_tw_5pct", "PI Trực tuyến Lai (+5%)", "#7C3AED", "-", "D"),
    ]
    ax = axes[0]
    for pol, lbl, col, ls, mk in styles:
        sub = h5[h5["policy"] == pol].sort_values("cluster_size")
        ax.plot(sub["cluster_size"], sub["jct_increase_pct"], color=col, ls=ls, marker=mk, lw=2.2, ms=5.8, label=lbl)
    ax.axhline(5.0, color="#DC2626", ls="-.", lw=1.4, label="Trần mục tiêu (+5%)")
    ax.set_xlabel("Số nút Helios (quá tải 32n -> dư tải 96n)")
    ax.set_ylabel("Độ tăng JCT thực đo (%)")
    ax.set_title("(a) Khả năng bám trần +5% JCT")
    ax.set_xticks(nodes)
    ax.grid(True, alpha=0.28)

    ax = axes[1]
    for pol, lbl, col, ls, mk in styles:
        sub = h5[h5["policy"] == pol].sort_values("cluster_size")
        ax.plot(sub["cluster_size"], sub["cost_savings_pct"], color=col, ls=ls, marker=mk, lw=2.2, ms=5.8)
    ax.set_xlabel("Số nút Helios")
    ax.set_ylabel("Tiết kiệm chi phí (%)")
    ax.set_title("(b) Lợi ích tiết kiệm ở vùng 64–96 nút")
    ax.set_xticks(nodes)
    ax.grid(True, alpha=0.28)
    ax.annotate("80n: 84,5% / 89,2%\nso với Tĩnh 70,7%", xy=(80, 89.2), xytext=(46, 84.0), fontsize=8.5,
                bbox=dict(boxstyle="round,pad=0.28", facecolor="#D1FAE5", edgecolor="#059669"),
                arrowprops=dict(arrowstyle="->", color="#059669"))

    ax = axes[2]
    for (trace_lbl, cs, col, ls) in [("helios", 64, "#059669", "-"), ("helios", 32, "#DC2626", "--"), ("helios_nonstationary", 64, "#2563EB", "-.")]:
        sub = tr[(tr["trace"] == trace_lbl) & (tr["cluster_size"] == cs)]
        lbl = f"{'Tải biến thiên' if 'non' in trace_lbl else 'Helios'} {cs} nút"
        ax.semilogy(sub["t"], sub["alpha_t"], color=col, ls=ls, lw=2.1, label=f"{lbl} (α_t)")
    ax.set_xlabel("Thời gian mô phỏng trôi qua (giờ)")
    ax.set_ylabel("Hệ số chờ α_t (thang log)")
    ax.set_title("(c) Quỹ đạo tự điều chỉnh hệ số chờ α_t theo trạng thái tải")
    ax.grid(True, alpha=0.28)
    ax.legend(fontsize=8.8, loc="upper right")

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=3, fontsize=8.3, bbox_to_anchor=(0.5, 0.00), frameon=True)
    fig.suptitle("Mô-đun B: Bộ điều khiển trực tuyến PI bám ngân sách JCT", fontsize=12.0, fontweight="bold", y=0.98)
    _save_fig(fig, "fig9_adaptive_controller.png")


def plot_fig10_rigor_and_raw_trace() -> None:
    np5 = pd.read_csv(RESULTS_DIR / "c4_nonpreempt_5seed_summary.csv")
    ovh = pd.read_csv(RESULTS_DIR / "c4_gpu_overhead_cross_trace_summary.csv")
    raw5 = pd.read_csv(RESULTS_DIR / "c5_raw_failed_summary.csv")

    fig = plt.figure(figsize=(9.0, 6.7))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.0, 1.0], hspace=0.42, wspace=0.30)
    axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])]

    ax = axes[0]
    fracs = [0, 25, 50, 75, 100]
    for tname, ls_t, prefix in [("helios", "-", "Helios"), ("philly", "--", "Philly")]:
        for pol, col, mk, pname in [("star_wait", "#D97706", "s", "Star-Wait"), ("selective_hybrid_tweedie", "#059669", "o", "Lai Tweedie")]:
            sub = np5[(np5["trace"] == tname) & (np5["policy"] == pol)].sort_values("nonpreempt_frac")
            ax.errorbar(fracs, sub["env_best_5_mean"], yerr=sub["env_best_5_sd"], color=col, ls=ls_t, marker=mk, lw=2.1, capsize=3.8, ms=5.8, label=f"{prefix}: {pname}")
    ax.set_xlabel("Tỷ lệ công việc không tạm dừng được (%)")
    ax.set_ylabel("Tiết kiệm tốt nhất <= +5% JCT (%)")
    ax.set_title("(a) 5 hạt giống không tạm dừng", fontsize=10.8)
    ax.set_xticks(fracs)
    ax.grid(True, alpha=0.28)
    ax.legend(fontsize=8.2, loc="lower left")

    ax = axes[1]
    p_ovh = ovh[ovh["trace"] == "philly"]
    regimes = ["ideal_0m", "moderate_2m_1m", "heavy_5m_2m"]
    r_labels = ["Lý tưởng\n(0p)", "Vừa\n(2p+1p/G)", "Nặng\n(5p+2p/G)"]
    x = np.arange(len(regimes))
    tw_5 = float(p_ovh[p_ovh["policy"] == "catboost_tweedie"]["pareto_5pct"].iloc[0])
    tw_2 = float(p_ovh[p_ovh["policy"] == "catboost_tweedie"]["pareto_2pct"].iloc[0])
    ax.axhline(tw_5, color="#2563EB", ls="--", lw=2.1, label=f"CB-Tweedie 0-thu hồi (+5%: {tw_5:.1f}%)")
    ax.axhline(tw_2, color="#60A5FA", ls=":", lw=1.9, label=f"CB-Tweedie 0-thu hồi (+2%: {tw_2:.1f}%)")
    for pol, col, mk, lbl in [("star_wait", "#D97706", "s", "Star-Wait (+5%)"), ("selective_hybrid_tweedie", "#059669", "o", "Lai Tweedie (+5%)"), ("selective_hybrid_hist", "#7C3AED", "^", "Lai TB LS (+5%)")]:
        vals = [float(p_ovh[(p_ovh["policy"] == pol) & (p_ovh["ovh_regime"] == r)]["pareto_5pct"].iloc[0]) for r in regimes]
        ax.plot(x, vals, color=col, marker=mk, lw=2.2, ms=6.2, label=lbl)
    sw_2 = [float(p_ovh[(p_ovh["policy"] == "star_wait") & (p_ovh["ovh_regime"] == r)]["pareto_2pct"].iloc[0]) for r in regimes]
    ax.plot(x, sw_2, color="#D97706", marker="x", ls=":", lw=1.8, label="Star-Wait (+2%)")
    ax.set_xticks(x)
    ax.set_xticklabels(r_labels, fontsize=8.8)
    ax.set_ylabel("Tiết kiệm chi phí (%)")
    ax.set_title("(b) Philly 36n: phụ trội theo GPU", fontsize=10.8)
    ax.set_ylim(-1, 29)
    ax.grid(True, alpha=0.28)
    ax.legend(fontsize=7.6, loc="upper right", framealpha=0.92)

    ax = axes[2]
    pol_order = ["oracle_compute", "star_wait", "selective_hybrid_tweedie", "catboost_tweedie", "selective_hybrid_hist", "resource_wait"]
    pol_lbls = ["Biết trước thật", "Star-Wait", "Lai Tweedie", "CB-Tweedie", "Lai TB LS", "Res-Wait"]
    x2 = np.arange(len(pol_order))
    w = 0.36
    h_vals = [float(raw5[(raw5["trace"] == "helios_raw") & (raw5["policy"] == p)]["pareto_5pct"].iloc[0]) for p in pol_order]
    p_vals = [float(raw5[(raw5["trace"] == "philly_raw") & (raw5["policy"] == p)]["pareto_5pct"].iloc[0]) for p in pol_order]
    b1 = ax.bar(x2 - w / 2, h_vals, width=w, color="#1D4ED8", label="Helios Thô (125k việc, 44% không hoàn thành)")
    b2 = ax.bar(x2 + w / 2, p_vals, width=w, color="#059669", label="Philly Thô (112k việc, 32% lỗi/hủy)")
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, hv + 1.2, f"{hv:.1f}%", ha="center", va="bottom", fontsize=8.4)
    ax.set_xticks(x2)
    ax.set_xticklabels(pol_lbls, fontsize=9.6)
    ax.set_ylabel("Tiết kiệm ở +5% JCT (%)")
    ax.set_title("(c) Đánh giá trên tập dữ liệu thô gồm cả đơn lỗi và bị hủy (+5% JCT)")
    ax.set_ylim(0, 82)
    ax.grid(True, axis="y", alpha=0.28)
    ax.legend(fontsize=9.0, loc="upper right")
    fig.suptitle("Mô-đun C: Kiểm toán 5 hạt giống, phụ trội Philly và dữ liệu thô", fontsize=12.4, fontweight="bold", y=1.01)
    _save_fig(fig, "fig10_rigor_and_raw_trace.png")


def plot_fig11_cloud_vm_realism() -> None:
    df = pd.read_csv(RESULTS_DIR / "d_cloud_vm_realism_summary.csv")
    regimes = ["continuous_0m", "discrete_vm_boot0m", "discrete_vm_boot2m", "discrete_vm_boot5m", "discrete_vm_boot2m_ovh2m1m"]
    r_labels = ["Liên tục\n(0p k.động)", "Gói VM\n(0p k.động)", "Gói VM\n+ 2p k.động", "Gói VM\n+ 5p k.động", "VM + 2p k.động\n+ 2p+1p/GPU"]
    policies = [
        ("catboost_tweedie", "CB-Tweedie (0 thu hồi)", "#2563EB"),
        ("selective_hybrid_tweedie", "Lai chọn lọc + Tweedie", "#059669"),
        ("selective_hybrid_hist", "Lai chọn lọc + TB LS", "#7C3AED"),
        ("star_wait", "Star-Wait (bài báo)", "#D97706"),
    ]
    fig, axes = plt.subplots(2, 1, figsize=(8.2, 6.4), sharex=True, gridspec_kw={"hspace": 0.28})
    fig.suptitle("Mô-đun D: Tác động bậc VM rời rạc (1/2/4/8 GPU) & độ trễ khởi động (Helios 64n)", fontsize=11.8, fontweight="bold", y=0.98)
    x = np.arange(len(regimes))
    w = 0.19
    for ax, col_name, ttl in [(axes[0], "pareto_2pct", "(a) Ngân sách +2% JCT trung bình"), (axes[1], "pareto_5pct", "(b) Ngân sách +5% JCT trung bình")]:
        for idx, (pol, lbl, col) in enumerate(policies):
            vals = [float(df[(df["regime"] == r) & (df["policy"] == pol)][col_name].iloc[0]) for r in regimes]
            bars = ax.bar(x + (idx - 1.5) * w, vals, width=w, color=col, label=lbl)
            for bar in bars:
                hv = bar.get_height()
                ax.text(bar.get_x() + bar.get_width() / 2, hv + 0.9, f"{hv:.1f}", ha="center", va="bottom", fontsize=8.0, rotation=90)
        ax.set_xticks(x)
        ax.set_xticklabels(r_labels, fontsize=9.2)
        ax.set_ylabel("Tiết kiệm so với No-Wait (%)")
        ax.set_title(ttl)
        ax.set_ylim(0, 78)
        ax.grid(True, axis="y", alpha=0.28)
    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=4, fontsize=8.3, bbox_to_anchor=(0.5, 0.00), frameon=True)
    _save_fig(fig, "fig11_cloud_vm_realism.png")


def plot_fig12_module_e_tail_contention() -> None:
    df_tail = pd.read_csv(RESULTS_DIR / "e1_tail_predictor_summary.csv")
    df_prof = pd.read_csv(RESULTS_DIR / "e1_profiling_stress.csv")
    df_e2 = pd.read_csv(RESULTS_DIR / "e2_correlated_and_contention.csv")
    bench = json.loads((RESULTS_DIR / "e1_local_microbench.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(2, 1, figsize=(8.8, 6.8), gridspec_kw={"hspace": 0.48})
    fig.suptitle("Mô-đun E: Khôi phục đuôi Two-Stage Hurdle, stress đo thử và thu hồi có tương quan", fontsize=11.6, fontweight="bold", y=0.98)

    # Panel (a): E1a & E1b Pareto +2% and +5%
    ax = axes[0]
    items_a = [
        ("CB-Tweedie", df_tail.loc[df_tail["predictor"] == "catboost_tweedie", "pareto_2pct"].iloc[0], df_tail.loc[df_tail["predictor"] == "catboost_tweedie", "pareto_5pct"].iloc[0]),
        ("Two-Stage\nHurdle", df_tail.loc[df_tail["predictor"] == "twostage_hurdle", "pareto_2pct"].iloc[0], df_tail.loc[df_tail["predictor"] == "twostage_hurdle", "pareto_5pct"].iloc[0]),
        ("Hurdle\n(γ=1,35)", df_tail.loc[df_tail["predictor"] == "hurdle_power135", "pareto_2pct"].iloc[0], df_tail.loc[df_tail["predictor"] == "hurdle_power135", "pareto_5pct"].iloc[0]),
        ("VIP 10%\nGauss 1m", df_prof.loc[df_prof["policy"] == "vip10_gauss_1m", "pareto_2pct"].iloc[0], df_prof.loc[df_prof["policy"] == "vip10_gauss_1m", "pareto_5pct"].iloc[0]),
        ("VIP 10% Student-t\n+ 15% lỗi (2m)", df_prof.loc[df_prof["policy"] == "vip10_heavytail_fail15_2m", "pareto_2pct"].iloc[0], df_prof.loc[df_prof["policy"] == "vip10_heavytail_fail15_2m", "pareto_5pct"].iloc[0]),
    ]
    x = np.arange(len(items_a))
    w = 0.34
    v2 = [float(i[1]) for i in items_a]
    v5 = [float(i[2]) for i in items_a]
    b1 = ax.bar(x - w / 2, v2, width=w, color="#2563EB", label="Pareto +2% JCT")
    b2 = ax.bar(x + w / 2, v5, width=w, color="#059669", label="Pareto +5% JCT")
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, hv + 1.0, f"{hv:.1f}%", ha="center", va="bottom", fontsize=8.0)
    ax.set_xticks(x)
    ax.set_xticklabels([i[0] for i in items_a], fontsize=8.8)
    ax.set_ylabel("Tiết kiệm chi phí (%)")
    ax.set_ylim(0, 92)
    ax.set_title("(a) E1a/E1b: Khôi phục đuôi trên Helios 64n và thử tải stress với nhịp phần cứng đo thật")
    ax.grid(True, axis="y", alpha=0.28)
    ax.legend(loc="upper left", fontsize=8.4)
    w_mib = float(bench["mean_write_mb_s"])
    cv_m = float(bench["step_timing"]["cv"])
    ax.text(0.99, 0.94, f"Đo phần cứng thật: write+fsync={w_mib:.0f} MiB/s | step CV={cv_m:.3f}",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.0,
            bbox=dict(boxstyle="round,pad=0.25", facecolor="#eff6ff", edgecolor="#93c5fd"))

    # Panel (b): E2 correlated non-preemptible + shared checkpoint bandwidth contention (+2% JCT)
    ax2 = axes[1]
    reg_order = ["rand50_bw_inf", "corr_user_bw_inf", "corr_multigpu_bw_inf", "corr_multigpu_bw40g", "corr_multigpu_bw25g", "corr_multigpu_bw10g"]
    reg_lbls = ["Ngẫu nhiên\n50% (∞ BW)", "Theo User\n31,4% (∞ BW)", "Đa GPU\n33,9% (∞ BW)", "Đa GPU\n40 Gbps", "Đa GPU\n25 Gbps", "Đa GPU\n10 Gbps"]
    xr = np.arange(len(reg_order))
    sw_2 = []
    sh_2 = []
    sh_5 = []
    for rg in reg_order:
        r_sw = df_e2[(df_e2["regime"] == rg) & (df_e2["policy"] == "star_wait")]["pareto_2pct"].iloc[0]
        sw_2.append(0.0 if pd.isna(r_sw) else float(r_sw))
        sh_2.append(float(df_e2[(df_e2["regime"] == rg) & (df_e2["policy"] == "selective_hybrid_tweedie")]["pareto_2pct"].iloc[0]))
        sh_5.append(float(df_e2[(df_e2["regime"] == rg) & (df_e2["policy"] == "selective_hybrid_tweedie")]["pareto_5pct"].iloc[0]))
    ax2.plot(xr, sh_5, color="#047857", ls="--", marker="^", lw=2.2, ms=6.0, label="Lai chọn lọc Tweedie (+5% JCT)")
    ax2.plot(xr, sh_2, color="#059669", ls="-", marker="P", lw=2.4, ms=6.2, label="Lai chọn lọc Tweedie (+2% JCT)")
    ax2.plot(xr, sw_2, color="#D97706", ls=":", marker="*", lw=2.4, ms=7.5, label="Star-Wait gốc (+2% JCT; mất biên ở User)")
    for i, val in enumerate(sw_2):
        txt = "N/A" if i == 1 else f"{val:.1f}%"
        ax2.text(i, val + 1.8, txt, ha="center", va="bottom", fontsize=8.0, color="#b45309", fontweight="bold")
    for i, val in enumerate(sh_2):
        ax2.text(i, val - 5.2, f"{val:.1f}%", ha="center", va="top", fontsize=8.0, color="#065f46", fontweight="bold")
    ax2.set_xticks(xr)
    ax2.set_xticklabels(reg_lbls, fontsize=8.6)
    ax2.set_ylabel("Tiết kiệm Pareto (%)")
    ax2.set_ylim(-2, 76)
    ax2.set_title("(b) E2: Sụp đổ của Star-Wait khi tác vụ đa GPU/theo user không tạm dừng được và nghẽn 40->10 Gbps")
    ax2.grid(True, alpha=0.28)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3, fontsize=8.1, frameon=True)
    _save_fig(fig, "fig12_module_e_tail_contention.png")


def plot_fig13_module_f_cloud_market() -> None:
    df = pd.read_csv(RESULTS_DIR / "f_cloud_market_summary.csv")
    reg_order = ["unlim_fixed", "quota_512", "quota_256", "quota_128", "spot_dyn_egress", "spot_rev5pct_egress"]
    reg_lbls = ["Vô hạn\ncố định", "Hạn mức\n512 GPU", "Hạn mức\n256 GPU", "Hạn mức\n128 GPU", "Spot+Egress\n(256 GPU)", "Spot+Thu hồi\n5%/h+Egress"]
    policies = [
        ("catboost_tweedie", "CB-Tweedie", "#2563EB"),
        ("price_aware_tweedie", "Tweedie theo giá Spot", "#059669"),
        ("selective_hybrid_tweedie", "Lai chọn lọc Tweedie", "#7C3AED"),
        ("star_wait", "Star-Wait", "#D97706"),
    ]
    fig, axes = plt.subplots(2, 1, figsize=(8.8, 6.4), sharex=True, gridspec_kw={"hspace": 0.28})
    fig.suptitle("Mô-đun F: Hạn mức GPU đám mây, giá Spot biến động, thu hồi Spot và phí egress (Helios 64n)", fontsize=11.6, fontweight="bold", y=0.98)
    x = np.arange(len(reg_order))
    w = 0.20
    for ax, col_name, ttl in [(axes[0], "pareto_2pct", "(a) Ngân sách +2% JCT trung bình (Pareto)"), (axes[1], "pareto_5pct", "(b) Ngân sách +5% JCT trung bình (Pareto)")]:
        for idx, (pol, lbl, col) in enumerate(policies):
            vals = []
            for rg in reg_order:
                sub = df[(df["regime"] == rg) & (df["policy"] == pol)]
                vals.append(float(sub[col_name].iloc[0]) if not sub.empty else 0.0)
            bars = ax.bar(x + (idx - 1.5) * w, vals, width=w, color=col, label=lbl)
            for bar, val in zip(bars, vals):
                if val > 0.1:
                    ax.text(bar.get_x() + bar.get_width() / 2, val + 1.0, f"{val:.1f}", ha="center", va="bottom", fontsize=7.6, rotation=90)
        ax.set_xticks(x)
        ax.set_xticklabels(reg_lbls, fontsize=8.8)
        ax.set_ylabel("Tiết kiệm chi phí (%)")
        ax.set_title(ttl)
        ax.set_ylim(0, 104)
        ax.grid(True, axis="y", alpha=0.28)
    axes[0].annotate("Star-Wait tụt còn 31,2–31,3% (+2%)\nCB-Tweedie dẫn đầu 46,7% (+15,4 đ%)",
                     xy=(4.3, 31.3), xytext=(3.15, 10.0), fontsize=8.0, color="#92400e", fontweight="bold",
                     bbox=dict(boxstyle="round,pad=0.25", facecolor="#fef3c7", edgecolor="#f59e0b"),
                     arrowprops=dict(arrowstyle="->", color="#d97706"))
    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=4, fontsize=8.3, bbox_to_anchor=(0.5, 0.00), frameon=True)
    _save_fig(fig, "fig13_module_f_cloud_market.png")


def plot_fig14_module_g_heterogeneity() -> None:
    df = pd.read_csv(RESULTS_DIR / "g_heterogeneity_summary.csv")
    reg_order = ["homo_static0", "homo_static15m", "cloud_fast08_wan25g", "cloud_eq10_wan25g", "cloud_slow125_comm40_wan10g"]
    reg_lbls = ["Đồng nhất\n0p trễ", "Đồng nhất\n+15p tĩnh", "Cloud 0,8×\nWAN 25G", "Cloud 1,0×\nWAN 25G", "Cloud 1,25×\nLiên nút 40%·10G"]
    policies = [
        ("catboost_tweedie", "CB-Tweedie", "#2563EB"),
        ("hetero_aware_tweedie", "Hetero-Aware Tweedie (nhân quả)", "#059669"),
        ("selective_hybrid_tweedie", "Lai chọn lọc Tweedie", "#7C3AED"),
        ("star_wait", "Star-Wait", "#D97706"),
    ]
    fig, axes = plt.subplots(2, 1, figsize=(8.8, 6.4), sharex=True, gridspec_kw={"hspace": 0.28})
    fig.suptitle("Mô-đun G: Dị thể GPU/liên nút trên đám mây & nghẽn mạng WAN theo dung lượng (Helios 64n)", fontsize=11.6, fontweight="bold", y=0.98)
    x = np.arange(len(reg_order))
    w = 0.20
    for ax, col_name, ttl in [(axes[0], "pareto_2pct", "(a) Biên Pareto ở +2% JCT"), (axes[1], "valfrozen_2pct", "(b) Triển khai đóng băng tham số kiểm định ở +2% JCT")]:
        for idx, (pol, lbl, col) in enumerate(policies):
            vals = []
            for rg in reg_order:
                sub = df[(df["regime"] == rg) & (df["policy"] == pol)]
                vals.append(float(sub[col_name].iloc[0]) if not sub.empty else 0.0)
            bars = ax.bar(x + (idx - 1.5) * w, vals, width=w, color=col, label=lbl)
            for bar, val in zip(bars, vals):
                if val > 0.1:
                    ax.text(bar.get_x() + bar.get_width() / 2, val + 1.0, f"{val:.1f}", ha="center", va="bottom", fontsize=7.6, rotation=90)
        ax.set_xticks(x)
        ax.set_xticklabels(reg_lbls, fontsize=8.8)
        ax.set_ylabel("Tiết kiệm chi phí (%)")
        ax.set_title(ttl)
        ax.set_ylim(0, 102)
        ax.grid(True, axis="y", alpha=0.28)
    axes[1].annotate("Hetero-Aware đạt 63,1%–70,4% đóng băng\n(vượt CB-Tweedie 28,5%–28,9% tới +41,5 đ%)",
                     xy=(3.88, 70.4), xytext=(1.05, 76.0), fontsize=8.2, color="#065f46", fontweight="bold",
                     bbox=dict(boxstyle="round,pad=0.25", facecolor="#d1fae5", edgecolor="#059669"),
                     arrowprops=dict(arrowstyle="->", color="#059669"))
    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=4, fontsize=8.2, bbox_to_anchor=(0.5, 0.00), frameon=True)
    _save_fig(fig, "fig14_module_g_heterogeneity.png")


def plot_fig15_module_h_fairness_sla() -> None:
    df = pd.read_csv(RESULTS_DIR / "h_fairness_sla_summary.csv")
    pol_order = ["no_wait", "catboost_tweedie", "sla_fair_tweedie", "star_wait", "selective_hybrid_tweedie"]
    pol_lbls = ["No-Wait", "CB-Tweedie", "SLA-Fair\nTweedie", "Star-Wait", "Lai\nTweedie"]

    fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.7), gridspec_kw={"wspace": 0.34})
    fig.subplots_adjust(top=0.80)
    fig.suptitle("Mô-đun H: Công bằng người dùng (Jain, P90 lạm phát) và cam kết SLA ưu tiên cao", fontsize=11.6, fontweight="bold", y=0.96)
    x = np.arange(len(pol_order))
    w = 0.35

    ax = axes[0]
    h_w10 = [float(df[(df["trace"] == "helios") & (df["policy"] == p)]["worst10_user_inflation"].iloc[0]) for p in pol_order]
    p_w10 = [float(df[(df["trace"] == "philly") & (df["policy"] == p)]["worst10_user_inflation"].iloc[0]) for p in pol_order]
    b1 = ax.bar(x - w / 2, h_w10, width=w, color="#2563EB", label="Helios (P90 lạm phát user)")
    b2 = ax.bar(x + w / 2, p_w10, width=w, color="#059669", label="Philly (P90 lạm phát user)")
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, hv + 0.02, f"{hv:.2f}", ha="center", va="bottom", fontsize=7.2, rotation=90)
    ax.set_xticks(x)
    ax.set_xticklabels(pol_lbls, fontsize=8.4)
    ax.set_ylabel("Lạm phát JCT/runtime (P90 user)")
    ax.set_title("(a) Lạm phát P90 user (Jain -> 0,9955 / 0,9510)", fontsize=10.0)
    ax.set_ylim(0.9, 1.84)
    ax.grid(True, axis="y", alpha=0.28)
    ax.legend(fontsize=7.8, loc="upper right")

    ax2 = axes[1]
    h_sla = [float(df[(df["trace"] == "helios") & (df["policy"] == p)]["hp_sla_violation_pct"].iloc[0]) for p in pol_order]
    p_sla = [float(df[(df["trace"] == "philly") & (df["policy"] == p)]["hp_sla_violation_pct"].iloc[0]) for p in pol_order]
    b3 = ax2.bar(x - w / 2, h_sla, width=w, color="#DC2626", label="Vi phạm SLA — Helios (%)")
    b4 = ax2.bar(x + w / 2, p_sla, width=w, color="#EA580C", label="Vi phạm SLA — Philly (%)")
    for bars in (b3, b4):
        for bar in bars:
            hv = bar.get_height()
            lbl_s = "0%" if hv == 0.0 else f"{hv:.2f}%"
            ax2.text(bar.get_x() + bar.get_width() / 2, hv + 0.07, lbl_s, ha="center", va="bottom", fontsize=7.2, rotation=90 if hv > 0 else 0)
    ax2.set_xticks(x)
    ax2.set_xticklabels(pol_lbls, fontsize=8.4)
    ax2.set_ylabel("Tỷ lệ vi phạm SLA ưu tiên cao (%)")
    ax2.set_title("(b) Đánh đổi chi phí—SLA: Giảm vi phạm về 0%", fontsize=10.0)
    ax2.set_ylim(0, 4.4)
    ax2.grid(True, axis="y", alpha=0.28)
    ax2.legend(fontsize=7.8, loc="upper right")
    _save_fig(fig, "fig15_module_h_fairness_sla.png")


def plot_fig16_module_i_pi_drift_faults() -> None:
    df1 = pd.read_csv(RESULTS_DIR / "i1_guardrail_pi_summary.csv")
    df2 = pd.read_csv(RESULTS_DIR / "i2_drift_retraining_summary.csv")
    df3 = pd.read_csv(RESULTS_DIR / "i3_infra_faults_summary.csv")

    fig = plt.figure(figsize=(9.4, 7.0))
    gs = GridSpec(2, 2, figure=fig, hspace=0.52, wspace=0.32, top=0.89)
    axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1])]
    fig.suptitle("Mô-đun I: Guardrail PI (s > 1,4), cập nhật trượt Q1–Q4 và lỗi hạ tầng cụm/đám mây", fontsize=11.6, fontweight="bold", y=0.97)

    # Panel (a): I1 JCT increase (+5% target) Helios 32-96n
    ax = axes[0]
    h1 = df1[df1["trace"] == "helios"]
    nodes = sorted(h1["cluster_size"].unique())
    for pol, lbl, col, ls, mk in [
        ("old_pi_5pct", "PI cũ (+5%)", "#DC2626", "--", "s"),
        ("guardrail_pi_5pct", "Guardrail PI (+5%)", "#059669", "-", "o"),
        ("guardrail_pi_2pct", "Guardrail PI (+2%)", "#2563EB", "-", "^"),
    ]:
        sub = h1[h1["policy"] == pol].sort_values("cluster_size")
        ax.plot(sub["cluster_size"], sub["jct_increase_pct"], color=col, ls=ls, marker=mk, lw=2.1, ms=5.2, label=lbl)
    ax.axhline(5.0, color="#DC2626", ls=":", lw=1.2, label="Trần +5%")
    ax.axhline(2.0, color="#2563EB", ls=":", lw=1.1, label="Trần +2%")
    ax.set_xticks(nodes)
    ax.set_xlabel("Số nút Helios (32n: s=1,74 -> 96n: s=0,58)")
    ax.set_ylabel("Tăng JCT thực đo (%)")
    ax.set_title("(a) I1: Bám trần dưới s > 1,4", fontsize=10.2)
    ax.grid(True, alpha=0.28)
    ax.legend(fontsize=7.3, loc="upper right", ncol=2)

    # Panel (b): I1 Savings (+2% / +5% target)
    ax = axes[1]
    for pol, lbl, col, ls, mk in [
        ("old_pi_2pct", "PI cũ (+2%)", "#F59E0B", "--", "s"),
        ("guardrail_pi_2pct", "Guardrail PI (+2%)", "#2563EB", "-", "^"),
        ("old_pi_5pct", "PI cũ (+5%)", "#DC2626", "--", "x"),
        ("guardrail_pi_5pct", "Guardrail PI (+5%)", "#059669", "-", "o"),
    ]:
        sub = h1[h1["policy"] == pol].sort_values("cluster_size")
        ax.plot(sub["cluster_size"], sub["cost_savings_pct"], color=col, ls=ls, marker=mk, lw=2.0, ms=5.0, label=lbl)
    ax.set_xticks(nodes)
    ax.set_xlabel("Số nút Helios")
    ax.set_ylabel("Tiết kiệm chi phí (%)")
    ax.set_title("(b) I1: Tiết kiệm vùng 32–96n", fontsize=10.2)
    ax.grid(True, alpha=0.28)
    ax.legend(fontsize=7.4, loc="upper left")

    # Panel (c): I2 drift Q1-Q4 tail amplitude recovery & MAE reduction
    ax = axes[2]
    xq = np.arange(len(df2))
    w = 0.34
    b1 = ax.bar(xq - w / 2, df2["static_top10_min"], width=w, color="#64748B", label="Tweedie tĩnh (tốp 10% dài)")
    b2 = ax.bar(xq + w / 2, df2["rolling_top10_min"], width=w, color="#059669", label="Huấn luyện trượt nhân quả")
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, hv + 10, f"{hv:.0f}", ha="center", va="bottom", fontsize=7.6)
    ax.set_xticks(xq)
    ax.set_xticklabels([f"{q}\n(MAE -{s-r:.1f}m)" for q, s, r in zip(df2["quarter"], df2["static_mae_min"], df2["rolling_mae_min"])], fontsize=8.0)
    ax.set_ylabel("Trung bình dự báo tốp 10% (phút)")
    ax.set_title("(c) I2: Cập nhật trượt nhân quả Q1–Q4", fontsize=10.2)
    ax.set_ylim(0, 860)
    ax.grid(True, axis="y", alpha=0.28)
    ax.legend(fontsize=7.6, loc="upper left")

    # Panel (d): I3 infrastructure faults + stragglers + spot revocations
    ax = axes[3]
    regs3 = ["clean_infra", "fault_mtbf24_strag5", "fault_mtbf12_strag10"]
    rlbl3 = ["Sạch\n(0 lỗi)", "MTBF 24h\n5% strag\n2% Spot", "MTBF 12h\n10% strag\n5% Spot"]
    x3 = np.arange(len(regs3))
    w3 = 0.24
    for idx, (pol, lbl, col) in enumerate([
        ("catboost_tweedie", "CB-Tweedie (+5%)", "#2563EB"),
        ("selective_hybrid_tweedie", "Lai Tweedie (+5%)", "#059669"),
        ("star_wait", "Star-Wait (+5%)", "#D97706"),
    ]):
        vals = [float(df3[(df3["regime"] == r) & (df3["policy"] == pol)]["pareto_5pct"].iloc[0]) for r in regs3]
        bars = ax.bar(x3 + (idx - 1) * w3, vals, width=w3, color=col, label=lbl)
        for bar, val in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, val + 1.0, f"{val:.1f}", ha="center", va="bottom", fontsize=7.5)
    ax.set_xticks(x3)
    ax.set_xticklabels(rlbl3, fontsize=8.0)
    ax.set_ylabel("Tiết kiệm Pareto +5% JCT (%)")
    ax.set_title("(d) I3: Lỗi nút, straggler & thu hồi Spot", fontsize=10.2)
    ax.set_ylim(0, 118)
    ax.grid(True, axis="y", alpha=0.28)
    ax.legend(fontsize=7.3, loc="upper right")
    _save_fig(fig, "fig16_module_i_pi_drift_faults.png")


def plot_fig17_module_j_pull_migration() -> None:
    df_j = pd.read_csv(RESULTS_DIR / "j_pull_migration_full.csv")
    df_j_test = df_j[df_j["split"] == "test"].copy()
    he_base = pd.read_csv(RESULTS_DIR / "test_pareto.csv")
    ph_base = pd.read_csv(RESULTS_DIR / "philly_pareto_test.csv")

    fig, axes = plt.subplots(1, 2, figsize=(9.8, 4.9), gridspec_kw={"wspace": 0.28})
    fig.suptitle(
        "Mô-đun J: Chuyển việc về khi cụm nội bộ có GPU trống (Pull-on-Free, 100% nhân quả)",
        fontsize=11.4,
        fontweight="bold",
        y=0.98,
    )

    def _plot_base(ax, base_df, pol, lbl, col, ls, lw, mk=None, zo=4):
        s = base_df[base_df["policy"] == pol].sort_values("jct_increase_pct")
        ax.plot(
            s["jct_increase_pct"], s["cost_savings_pct"],
            label=lbl, color=col, ls=ls, lw=lw,
            marker=mk, ms=4.2 if mk else 0, zorder=zo,
        )

    def _plot_j_curve(ax, trace_name, regime_name, pol, lbl, col, ls, lw, mk, zo=8):
        s = df_j_test[
            (df_j_test["trace"] == trace_name)
            & (df_j_test["regime"] == regime_name)
            & (df_j_test["policy"] == pol)
        ].sort_values("jct_increase_pct")
        if s.empty:
            return
        if len(s) == 1:
            ax.scatter(
                s["jct_increase_pct"], s["cost_savings_pct"],
                label=lbl, color=col, marker=mk, s=95,
                edgecolors="#111827", linewidths=0.8, zorder=zo + 2,
            )
        else:
            ax.plot(
                s["jct_increase_pct"], s["cost_savings_pct"],
                label=lbl, color=col, ls=ls, lw=lw,
                marker=mk, ms=4.8, zorder=zo,
            )

    # Panel (a): Helios 64n
    ax = axes[0]
    _plot_base(ax, he_base, "oracle_compute", "Biết trước thật (Compute-Wait)", "#DC2626", "--", 2.0, None, 6)
    _plot_base(ax, he_base, "star_wait", "Star-Wait gốc (lý tưởng)", "#D97706", ":", 2.1, "*", 5)
    _plot_base(ax, he_base, "catboost_tweedie", "CB-Tweedie (0 thu hồi)", "#2563EB", "-.", 1.8, None, 5)
    _plot_j_curve(ax, "helios", "ideal", "pull_tweedie_15m", "Pull-on-Free + Tweedie (lý tưởng)", "#111827", "-", 2.6, "o", 9)
    _plot_j_curve(ax, "helios", "vm_boot2m_ovh2m1m", "pull_tweedie_15m", "Pull-on-Free + Tweedie (VM + 2p + 2p+1p/GPU)", "#0D9488", "-", 2.1, "s", 8)
    _plot_j_curve(ax, "helios", "corr34_boot2m_ovh2m1m", "pull_tweedie_15m", "Pull-on-Free + Tweedie (33,9% đa GPU không dừng)", "#7C3AED", "--", 1.9, "^", 7)
    _plot_j_curve(ax, "helios", "ideal", "pull_note_15m", "Pull-on-Free Không-TE (0% JCT, lý tưởng)", "#059669", "", 0, "P", 10)
    ax.axvline(2.0, color="#94A3B8", ls=":", lw=1.0)
    ax.axvline(5.0, color="#94A3B8", ls=":", lw=1.0)
    ax.text(
        3.4, 6.0,
        "Tại +2% JCT (Helios 64n):\n"
        "• Lý tưởng: 57,9% (Star-Wait: 44,1%)\n"
        "• VM+phụ phí: 52,4% (Star-Wait: 34,2%)\n"
        "• 33,9% không dừng: 41,3% (vs 4,7%)",
        fontsize=7.3,
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#F0FDF4", edgecolor="#86EFAC", alpha=0.95),
    )
    ax.set_xlim(-0.3, 10.0)
    ax.set_ylim(-2.0, 96.0)
    ax.set_xlabel("Mức tăng JCT trung bình so với No-Wait (%)")
    ax.set_ylabel("Tiết kiệm chi phí đám mây (%)")
    ax.set_title("(a) Helios Venus (64 nút, s = 0,911)", fontsize=10.2)
    ax.grid(True, ls="--", alpha=0.30)

    # Panel (b): Philly 36n
    ax2 = axes[1]
    _plot_base(ax2, ph_base, "oracle_compute", "Biết trước thật (Compute-Wait)", "#DC2626", "--", 2.0, None, 6)
    _plot_base(ax2, ph_base, "star_wait", "Star-Wait gốc (lý tưởng)", "#D97706", ":", 2.1, "*", 5)
    _plot_base(ax2, ph_base, "catboost_tweedie", "CB-Tweedie (0 thu hồi)", "#2563EB", "-.", 1.8, None, 5)
    _plot_j_curve(ax2, "philly", "ideal", "pull_tweedie_15m", "Pull-on-Free + Tweedie (lý tưởng)", "#111827", "-", 2.6, "o", 9)
    _plot_j_curve(ax2, "philly", "vm_boot2m_ovh2m1m", "pull_tweedie_15m", "Pull-on-Free + Tweedie (VM + 2p + 2p+1p/GPU)", "#0D9488", "-", 2.1, "s", 8)
    _plot_j_curve(ax2, "philly", "ideal", "pull_note_15m", "Pull-on-Free Không-TE (0% JCT, lý tưởng)", "#059669", "", 0, "P", 10)
    ax2.axvline(2.0, color="#94A3B8", ls=":", lw=1.0)
    ax2.axvline(5.0, color="#94A3B8", ls=":", lw=1.0)
    ax2.text(
        3.4, 2.0,
        "Tại +2% JCT (Philly 36n):\n"
        "• Lý tưởng: 26,4% (Star-Wait: 6,2%)\n"
        "• VM+phụ phí: 24,3% (Biết thật: 15,8%)\n"
        "• Không-TE (0% JCT): 25,6%",
        fontsize=7.3,
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#F0FDF4", edgecolor="#86EFAC", alpha=0.95),
    )
    ax2.set_xlim(-0.3, 10.0)
    ax2.set_ylim(-1.0, 36.0)
    ax2.set_xlabel("Mức tăng JCT trung bình so với No-Wait (%)")
    ax2.set_ylabel("Tiết kiệm chi phí đám mây (%)")
    ax2.set_title("(b) Microsoft Philly (36 nút, s = 0,9125)", fontsize=10.2)
    ax2.grid(True, ls="--", alpha=0.30)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.01), ncol=3, frameon=True, fontsize=7.6)
    _save_fig(fig, "fig17_module_j_pull_migration.png")


def main() -> None:
    _configure_matplotlib()
    ASSETS_A4.mkdir(parents=True, exist_ok=True)

    # Conceptual diagrams (Ch1, Ch3)
    plot_ch1_hol_timeline()
    plot_ch1_hybrid_architecture()
    plot_ch3_method_pipeline()

    # Reproduction overlays (Ch2, all Figs 7-16)
    build_ch2_overlays()

    # Experimental plots (Ch4, 17 figures: fig1..fig17)
    protocol = json.loads((RESULTS_DIR / "protocol.json").read_text(encoding="utf-8"))
    plot_fig1_pareto(pd.read_csv(RESULTS_DIR / "test_pareto.csv"))
    plot_fig2_load_sweep(pd.read_csv(RESULTS_DIR / "test_load_sweep.csv"), protocol["best_catboost_on_validation"])
    plot_fig3_diagnostics(pd.read_csv(RESULTS_DIR / "decile_calibration.csv"), pd.read_csv(RESULTS_DIR / "pareto_matched_jct_test.csv"))
    plot_fig4_preemption_sensitivity(pd.read_csv(RESULTS_DIR / "preemption_overhead_summary.csv"))
    plot_fig5_gap1_mechanism_and_power()
    plot_fig6_philly_cross_trace()
    plot_fig7_gap2_realistic_preemption()
    plot_fig8_micro_profiling()
    plot_fig9_adaptive_controller()
    plot_fig10_rigor_and_raw_trace()
    plot_fig11_cloud_vm_realism()
    plot_fig12_module_e_tail_contention()
    plot_fig13_module_f_cloud_market()
    plot_fig14_module_g_heterogeneity()
    plot_fig15_module_h_fairness_sla()
    plot_fig16_module_i_pi_drift_faults()
    plot_fig17_module_j_pull_migration()
    print(f"\nALL 28 A4 FIGURES GENERATED IN {ASSETS_A4}")


if __name__ == "__main__":
    main()
