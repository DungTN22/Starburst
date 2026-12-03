"""Redraw fig1_2_hybrid_architecture.png and fig3_1_method_pipeline.png in the
clean pastel-card + numbered-circle-badge + decision-diamond style of Sơ đồ 1.
"""
from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Ellipse, Polygon, FancyArrowPatch

OUT_DIR = Path(
    r"j:\My Drive\Mạng máy tính - Đại học\Kỳ 1 năm 4 2026\các chuyên đề trong mạng máy tính và truyền thông dữ liệu\starburst_runtime_te\deliverables\assets_a4"
)

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Segoe UI", "DejaVu Sans", "Arial"]
plt.rcParams["mathtext.fontset"] = "dejavusans"

BG = "#FAF9F6"
TEXT_DARK = "#1F2937"
TEXT_SUB = "#4B5563"
ARROW_COL = "#4B5563"

PALETTE = {
    "blue":   ("#EBF3FA", "#4A86B8"),
    "green":  ("#EAF6EE", "#4B9768"),
    "coral":  ("#FDEEEB", "#C86A58"),
    "amber":  ("#FEF6E6", "#C88A2E"),
    "purple": ("#F3ECF8", "#8A5BA8"),
    "slate":  ("#EFF2F5", "#64748B"),
}


def draw_card(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    badge: str,
    title: str,
    lines: list[str],
    theme: str = "blue",
    title_fs: float = 9.5,
    body_fs: float = 8.1,
) -> None:
    fill, edge = PALETTE[theme]
    box = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.0,rounding_size=0.016",
        facecolor=fill,
        edgecolor=edge,
        linewidth=1.45,
        zorder=2,
    )
    ax.add_patch(box)

    # Numbered circular badge on left (aspect-ratio corrected to true circle)
    fig_w, fig_h = ax.figure.get_size_inches()
    cx = x + 0.040
    cy = y + h * 0.50
    rx = 0.0175
    ry = rx * (fig_w / fig_h)
    circ = Ellipse((cx, cy), width=2 * rx, height=2 * ry, facecolor=edge, edgecolor="white", linewidth=1.1, zorder=4)
    ax.add_patch(circ)
    ax.text(
        cx,
        cy,
        badge,
        color="white",
        fontsize=8.2,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=5,
    )

    # Centered text block in remaining area to the right of badge
    tx = x + 0.068 + (w - 0.078) * 0.5
    n_lines = len(lines)
    if n_lines >= 3:
        y_positions = [y + h * 0.80, y + h * 0.56, y + h * 0.36, y + h * 0.16]
    elif n_lines == 2:
        y_positions = [y + h * 0.77, y + h * 0.46, y + h * 0.20]
    else:
        y_positions = [y + h * 0.68, y + h * 0.30]

    ax.text(
        tx,
        y_positions[0],
        title,
        color=TEXT_DARK,
        fontsize=title_fs,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=4,
    )
    for i, line in enumerate(lines):
        ax.text(
            tx,
            y_positions[i + 1],
            line,
            color=TEXT_SUB,
            fontsize=body_fs,
            ha="center",
            va="center",
            zorder=4,
        )


def draw_pill(ax, cx: float, cy: float, w: float, h: float, text: str, theme: str = "slate") -> None:
    fill, edge = PALETTE[theme]
    box = FancyBboxPatch(
        (cx - w / 2, cy - h / 2),
        w,
        h,
        boxstyle="round,pad=0.0,rounding_size=0.012",
        facecolor=fill,
        edgecolor=edge,
        linewidth=1.1,
        zorder=3,
    )
    ax.add_patch(box)
    ax.text(cx, cy, text, color=TEXT_DARK, fontsize=8.0, fontweight="bold", ha="center", va="center", zorder=4)


def draw_diamond(ax, cx: float, cy: float, rx: float, ry: float, text: str) -> None:
    pts = [(cx, cy + ry), (cx + rx, cy), (cx, cy - ry), (cx - rx, cy)]
    poly = Polygon(pts, closed=True, facecolor="#FEF9E7", edgecolor="#B8860B", linewidth=1.35, zorder=3)
    ax.add_patch(poly)
    ax.text(cx, cy, text, color=TEXT_DARK, fontsize=8.0, fontweight="bold", ha="center", va="center", zorder=4)


def arrow(ax, x1: float, y1: float, x2: float, y2: float, rad: float = 0.0) -> None:
    arr = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        arrowstyle="-|>,head_length=6,head_width=3.6",
        color=ARROW_COL,
        linewidth=1.35,
        connectionstyle=f"arc3,rad={rad}",
        zorder=3,
    )
    ax.add_patch(arr)


def build_method_pipeline() -> None:
    fig, ax = plt.subplots(figsize=(10.4, 8.2), dpi=300)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Header
    ax.text(
        0.5, 0.962,
        "QUY TRÌNH LẬP LỊCH ĐÁM MÂY LAI NHÂN QUẢ ĐỀ XUẤT",
        color=TEXT_DARK, fontsize=13.0, fontweight="bold", ha="center", va="center",
    )
    ax.text(
        0.5, 0.933,
        "Dự báo bảo toàn đuôi · Cổng chi phí VIP · Pull-on-Free khi GPU trống · Guardrail PI",
        color=TEXT_SUB, fontsize=9.0, ha="center", va="center",
    )

    # Step 1
    draw_card(
        ax, 0.14, 0.805, 0.72, 0.100, "1",
        "Trích xuất đặc trưng nhân quả (Min-Heap chống rò rỉ)",
        [
            r"Chia ngặt theo thời gian nộp · Chỉ rút việc đã hoàn tất ($t_{\mathrm{finish}} < t_{\mathrm{sub}}$)",
            "Cập nhật thống kê trượt theo người dùng, hàng đợi, cặp (người dùng, GPU) và toàn cục",
        ],
        theme="blue",
    )
    arrow(ax, 0.50, 0.805, 0.50, 0.772)

    # Step 2
    draw_card(
        ax, 0.14, 0.672, 0.72, 0.100, "2",
        "Dự báo bảo toàn đuôi & Hiệu chỉnh lũy thừa (Khắc phục Khoảng trống 1)",
        [
            r"CatBoost-Tweedie ($p=1{,}5$ Helios / $1{,}7$ Philly) hoặc Two-Stage Hurdle hướng tới $\mathbb{E}[t\mid x]$",
            r"Hiệu chỉnh lũy thừa $w^*(j) = \alpha\,c_j\,\hat{t}_j^{\,\gamma}$ ($\gamma=1{,}6$ chọn trên tập kiểm định)",
        ],
        theme="green",
    )
    arrow(ax, 0.50, 0.672, 0.50, 0.638)

    # Step 3
    draw_card(
        ax, 0.14, 0.538, 0.72, 0.100, "3",
        "Cổng chọn lọc chi phí VIP (Khóa ngưỡng trên tập kiểm định)",
        [
            r"Kiểm tra $\hat{C}_j = c_j \hat{t}_j \geq \tau_q$ (tốp $10\%$ đắt nhất) $\rightarrow$ giảm giữ chờ oan $69{,}4\% \to 8{,}96\%$",
            "Việc nhỏ dưới ngưỡng tràn thẳng lên đám mây, bảo vệ hàng vạn đơn ngắn không kẹt hàng đợi",
        ],
        theme="blue",
    )

    # Split to two parallel branches
    ax.plot([0.50, 0.50], [0.538, 0.508], color=ARROW_COL, lw=1.35, zorder=2)
    ax.plot([0.27, 0.73], [0.508, 0.508], color=ARROW_COL, lw=1.35, zorder=2)
    arrow(ax, 0.27, 0.508, 0.27, 0.484)
    arrow(ax, 0.73, 0.508, 0.73, 0.484)

    draw_pill(ax, 0.27, 0.466, 0.30, 0.032, "NHÁNH LẬP LỊCH & CHUYỂN VIỆC", theme="coral")
    draw_pill(ax, 0.73, 0.466, 0.30, 0.032, "NHÁNH ĐIỀU KHIỂN QUÁ TẢI", theme="amber")
    arrow(ax, 0.27, 0.450, 0.27, 0.425)
    arrow(ax, 0.73, 0.450, 0.73, 0.425)

    # Step 4A & 4B
    draw_card(
        ax, 0.05, 0.305, 0.44, 0.120, "4A",
        "Pull-on-Free Migration",
        [
            "Loại bỏ chờ vòng hai: việc tràn chạy tiếp trên mây",
            "Khi cụm nội bộ trống GPU: kéo việc lưu trạng thái",
            r"Xếp hạng Lindy $S(j,t)$, lọc $\hat{t}_{\mathrm{rem}}\geq 1{,}5\Delta_{\mathrm{ovh}}$",
        ],
        theme="coral",
        title_fs=9.2,
        body_fs=7.7,
    )
    draw_card(
        ax, 0.51, 0.305, 0.44, 0.120, "4B",
        "Điều khiển Guardrail PI",
        [
            r"Phanh tiền tiếp $b_{\mathrm{now}}\in[0{,}02;\,1]$ theo tồn đọng $b_{\mathrm{q},t}$",
            r"Chống bão hòa tích phân bất đối xứng $I_t$ khi $e_t<0$",
            r"Đưa vượt trần quá tải ($s=1{,}741$) về $0/22$ cấu hình",
        ],
        theme="amber",
        title_fs=9.2,
        body_fs=7.7,
    )

    # Merge into Step 5
    ax.plot([0.27, 0.27], [0.305, 0.275], color=ARROW_COL, lw=1.35, zorder=2)
    ax.plot([0.73, 0.73], [0.305, 0.275], color=ARROW_COL, lw=1.35, zorder=2)
    ax.plot([0.27, 0.73], [0.275, 0.275], color=ARROW_COL, lw=1.35, zorder=2)
    arrow(ax, 0.50, 0.275, 0.50, 0.248)

    # Step 5
    draw_card(
        ax, 0.11, 0.145, 0.78, 0.103, "5",
        "Khung kiểm chứng thực tế đa chiều (Mô-đun A–J) & Đối chứng công bằng",
        [
            "Helios (64n) & Philly (36n) + Dữ liệu thô lỗi/hủy · VM rời rạc + boot + checkpoint-resume",
            "Đo phần cứng NVMe/CPU · Spot/egress · Dị thể WAN · Công bằng SLA · Trôi $Q_1$–$Q_4$ · Lỗi nút",
        ],
        theme="green",
    )
    arrow(ax, 0.50, 0.145, 0.50, 0.118)

    # Step 6 (Final output card)
    draw_card(
        ax, 0.18, 0.022, 0.64, 0.095, "6",
        "Kiểm chứng tự động & Đầu ra (23/23 Unit Tests PASS)",
        [
            "Biên nội suy (+2%/+5% JCT), điểm lưới ($p_{90}$ JCT) và cấu hình khóa không rò rỉ",
            "Tiết kiệm tới 57,9%–70,6% (Helios) · 26,4%–28,2% (Philly) · 0/22 vượt trần quá tải",
        ],
        theme="purple",
    )

    out_path = OUT_DIR / "fig3_1_method_pipeline.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.14, facecolor=BG)
    plt.close(fig)
    print("Saved:", out_path)


def build_hybrid_architecture() -> None:
    fig, ax = plt.subplots(figsize=(10.4, 7.6), dpi=300)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(
        0.5, 0.960,
        "KIẾN TRÚC LẬP LỊCH ĐÁM MÂY LAI STARBURST & BA KHOẢNG TRỐNG THỰC TIỄN",
        color=TEXT_DARK, fontsize=12.4, fontweight="bold", ha="center", va="center",
    )
    ax.text(
        0.5, 0.930,
        "Wait-then-Cloud · Lập lịch vượt hàng (Out-of-Order) · Compute-Wait / Star-Wait · Phản hồi trực tuyến",
        color=TEXT_SUB, fontsize=8.8, ha="center", va="center",
    )

    # Step 1: Arrival
    draw_card(
        ax, 0.16, 0.800, 0.68, 0.098, "1",
        "Tiếp nhận công việc GPU tại thời điểm nộp",
        [
            r"Công việc $j$ có nhu cầu $r_{jk}$ (đơn giá $c_j = \Sigma_k W_k r_{jk}$), thời lượng thật $t_j$ chưa biết",
            "Gán hạn chờ tối đa $w^*(j)$: Resource-Wait / Compute-Wait ($\\alpha c_j \\hat{t}_j$) / Star-Wait ($w_1=0$)",
        ],
        theme="blue",
    )
    arrow(ax, 0.50, 0.800, 0.50, 0.764)

    # Decision 1: On-prem free?
    draw_diamond(ax, 0.50, 0.708, 0.165, 0.055, "Cụm nội bộ\nđủ GPU trống?")

    # Left branch: YES -> On-prem execution
    ax.plot([0.335, 0.22], [0.708, 0.708], color=ARROW_COL, lw=1.35, zorder=2)
    arrow(ax, 0.22, 0.708, 0.22, 0.628)
    ax.text(0.28, 0.725, "Có", color="#2F6F4E", fontsize=8.4, fontweight="bold", ha="center")

    draw_card(
        ax, 0.04, 0.505, 0.36, 0.122, "2A",
        "Chạy tại cụm nội bộ ($M$ nút)",
        [
            "Chi phí chìm (0 đồng thuê mây)",
            "Duyệt vượt hàng (Out-of-Order)",
            "tránh tắc nghẽn đầu hàng (HoL)",
        ],
        theme="green",
        title_fs=9.0,
        body_fs=7.8,
    )

    # Right branch: NO -> OO Waiting Queue
    ax.plot([0.665, 0.76], [0.708, 0.708], color=ARROW_COL, lw=1.35, zorder=2)
    arrow(ax, 0.76, 0.708, 0.76, 0.628)
    ax.text(0.71, 0.725, "Chưa đủ", color="#B45309", fontsize=8.4, fontweight="bold", ha="center")

    draw_card(
        ax, 0.54, 0.505, 0.42, 0.122, "2B",
        "Hàng đợi nội bộ có hạn chờ $w^*(j)$",
        [
            r"Khoảng trống 1: hồi quy log-MSE bị co đuôi $\hat{t}=\kappa t^\eta$",
            "đẩy sớm việc đắt nhất ra đám mây (tụt còn 40,52%)",
            r"Khoảng trống 3: PI cơ sở phản hồi trễ khi $s>1{,}4$",
        ],
        theme="amber",
        title_fs=9.0,
        body_fs=7.7,
    )

    # Queue -> On-prem if GPU frees before w*(j)
    arrow(ax, 0.54, 0.566, 0.40, 0.566)
    ax.text(0.47, 0.583, "Trống GPU\ntrước $w^*(j)$", color="#2F6F4E", fontsize=7.4, fontweight="bold", ha="center", va="bottom")

    # Queue -> Cloud spill after timeout
    arrow(ax, 0.75, 0.505, 0.75, 0.435)
    ax.text(0.84, 0.468, "Hết hạn $w^*(j)$", color="#B91C1C", fontsize=7.8, fontweight="bold", ha="center")

    # Step 3: Cloud execution
    draw_card(
        ax, 0.52, 0.305, 0.44, 0.130, "3",
        "Tràn lên đám mây công cộng",
        [
            "Chịu bậc VM rời rạc (1/2/4/8 GPU), trễ khởi động 2–5p",
            "Tính phí theo đơn giá $c_j$, Spot/egress và thu hồi Spot",
            r"Star-Wait thăm dò $15$p $\rightarrow$ rút về chờ vòng hai $w_2(j)$",
        ],
        theme="coral",
        title_fs=9.0,
        body_fs=7.7,
    )

    # Gap 2 box on bottom-left (Preemption return / Pull-on-Free)
    draw_card(
        ax, 0.04, 0.305, 0.40, 0.130, "G2",
        "Khoảng trống 2: Vòng thu hồi Star-Wait",
        [
            "Chờ vòng hai dễ tràn lại lần hai (gấp đôi boot/phụ phí)",
            "33,9% việc đa GPU không tạm dừng $\\rightarrow$ tụt còn 4,7%",
            "Giải pháp: Pull-on-Free chỉ kéo khi cụm nội bộ trống GPU",
        ],
        theme="purple",
        title_fs=8.9,
        body_fs=7.6,
    )
    arrow(ax, 0.52, 0.370, 0.44, 0.370)
    arrow(ax, 0.22, 0.435, 0.22, 0.505)
    ax.text(0.145, 0.470, "Kéo về\nkhi trống", color="#6B21A8", fontsize=7.5, fontweight="bold", ha="center")

    # Bottom summary banner (Step 4: Completion & Feedback)
    ax.plot([0.22, 0.22], [0.305, 0.195], color=ARROW_COL, lw=1.25, ls="--", zorder=2)
    ax.plot([0.74, 0.74], [0.305, 0.195], color=ARROW_COL, lw=1.25, ls="--", zorder=2)
    arrow(ax, 0.22, 0.195, 0.22, 0.150)
    arrow(ax, 0.74, 0.195, 0.74, 0.150)

    draw_card(
        ax, 0.12, 0.035, 0.76, 0.115, "4",
        "Hoàn tất công việc, ghi nhận chi phí & Vòng phản hồi trực tuyến",
        [
            r"Đo tiết kiệm chi phí $\mathrm{Savings} = 100(1 - C_\pi/C_0)$ và mức tăng độ trễ $\Delta\mathrm{JCT}$ so với No-Wait",
            r"Cập nhật thống kê lịch sử nhân quả (min-heap) & hiệu chỉnh $\alpha_{\mathrm{eff}}(t)$ qua Guardrail PI (0/22 vượt trần)",
        ],
        theme="blue",
    )

    out_path = OUT_DIR / "fig1_2_hybrid_architecture.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.14, facecolor=BG)
    plt.close(fig)
    print("Saved:", out_path)


if __name__ == "__main__":
    build_hybrid_architecture()
    build_method_pipeline()
