"""Build widescreen 16:9 PowerPoint presentation deck (15 slides) with dynamic aspect-ratio image fitting."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Tuple

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import ASSETS_DIR, DELIVERABLES_DIR as DELIV_DIR, PROJECT_ROOT as BASE_DIR  # noqa: E402
PPTX_PATH = DELIV_DIR / "Slide_Bao_cao_Starburst.pptx"

SLIDE_W = 13.333
SLIDE_H = 7.5
TOTAL_SLIDES = 19

C_NAVY = RGBColor(0x0F, 0x17, 0x2A)
C_BLUE = RGBColor(0x1D, 0x4E, 0xD8)
C_EMERALD = RGBColor(0x04, 0x78, 0x57)
C_AMBER = RGBColor(0xB4, 0x53, 0x09)
C_SLATE = RGBColor(0x33, 0x41, 0x55)
C_MUTED = RGBColor(0x64, 0x74, 0x8B)
C_BG = RGBColor(0xF8, 0xFA, 0xFC)
C_CARD = RGBColor(0xFF, 0xFF, 0xFF)
C_BORDER = RGBColor(0xCB, 0xD5, 0xE1)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _set_slide_bg(slide, color: RGBColor = C_BG) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_header(slide, title: str, tag: str, page_num: int) -> None:
    # Top bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(SLIDE_W), Inches(0.92))
    bar.fill.solid()
    bar.fill.fore_color.rgb = C_NAVY
    bar.line.fill.background()

    # Accent stripe
    stripe = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.92), Inches(SLIDE_W), Inches(0.05))
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = C_BLUE
    stripe.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(9.8), Inches(0.65))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title
    r.font.name = "Arial"
    r.font.size = Pt(22)
    r.font.bold = True
    r.font.color.rgb = C_WHITE

    tb_tag = slide.shapes.add_textbox(Inches(10.4), Inches(0.24), Inches(2.4), Inches(0.42))
    tf_t = tb_tag.text_frame
    p_t = tf_t.paragraphs[0]
    p_t.alignment = PP_ALIGN.RIGHT
    r_t = p_t.add_run()
    r_t.text = f"{tag}  |  {page_num}/{TOTAL_SLIDES}"
    r_t.font.name = "Arial"
    r_t.font.size = Pt(11)
    r_t.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)


def _add_card(slide, left: float, top: float, width: float, height: float, fill_rgb: RGBColor = C_CARD, border_rgb: RGBColor = C_BORDER):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    shp.adjustments[0] = 0.03
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_rgb
    shp.line.color.rgb = border_rgb
    shp.line.width = Pt(1.0)
    return shp


def _add_bullets(slide, left: float, top: float, width: float, height: float, title: str, items: List[Tuple[str, str]], title_color: RGBColor = C_BLUE, font_size: int = 13) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True

    p0 = tf.paragraphs[0]
    p0.space_after = Pt(6)
    r0 = p0.add_run()
    r0.text = title
    r0.font.name = "Arial"
    r0.font.size = Pt(font_size + 2)
    r0.font.bold = True
    r0.font.color.rgb = title_color

    for lead, body in items:
        p = tf.add_paragraph()
        p.space_after = Pt(5)
        r1 = p.add_run()
        r1.text = "• " + lead
        r1.font.name = "Arial"
        r1.font.size = Pt(font_size)
        r1.font.bold = True
        r1.font.color.rgb = C_NAVY
        r2 = p.add_run()
        r2.text = body
        r2.font.name = "Arial"
        r2.font.size = Pt(font_size)
        r2.font.color.rgb = C_SLATE


def _add_image_fit(slide, img_name: str, box_left: float, box_top: float, box_w: float, box_h: float, caption: str = "") -> None:
    path = ASSETS_DIR / img_name
    with Image.open(path) as im:
        iw, ih = im.size
    aspect = iw / ih
    avail_h = box_h - (0.32 if caption else 0.0)
    if box_w / avail_h > aspect:
        draw_h = avail_h
        draw_w = draw_h * aspect
    else:
        draw_w = box_w
        draw_h = draw_w / aspect
    x = box_left + (box_w - draw_w) / 2.0
    y = box_top + (avail_h - draw_h) / 2.0
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(draw_w), height=Inches(draw_h))

    if caption:
        tb = slide.shapes.add_textbox(Inches(box_left), Inches(box_top + avail_h + 0.02), Inches(box_w), Inches(0.28))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = caption
        r.font.name = "Arial"
        r.font.size = Pt(10.5)
        r.font.italic = True
        r.font.color.rgb = C_MUTED


def _add_styled_table(slide, left: float, top: float, width: float, height: float, headers: List[str], rows: List[List[str]], font_size: int = 11) -> None:
    shape = slide.shapes.add_table(1 + len(rows), len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = shape.table
    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_NAVY
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h
        r.font.name = "Arial"
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for i, row in enumerate(rows):
        bg = RGBColor(0xF1, 0xF5, 0xF9) if i % 2 == 1 else C_WHITE
        for j, val in enumerate(row):
            cell = tbl.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.name = "Arial"
            r.font.size = Pt(font_size)
            r.font.color.rgb = C_NAVY


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    # Slide 1: Title
    s1 = prs.slides.add_slide(blank)
    _set_slide_bg(s1, C_NAVY)
    acc = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.35), Inches(1.4), Inches(0.08))
    acc.fill.solid()
    acc.fill.fore_color.rgb = RGBColor(0x38, 0xBD, 0xF8)
    acc.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.8), Inches(1.65), Inches(11.7), Inches(3.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.space_after = Pt(14)
    r = p.add_run()
    r.text = "Tái lập & Cải tiến Starburst (USENIX ATC 2024)"
    r.font.name = "Arial"
    r.font.size = Pt(36)
    r.font.bold = True
    r.font.color.rgb = C_WHITE

    p2 = tf.add_paragraph()
    p2.space_after = Pt(18)
    r2 = p2.add_run()
    r2.text = "Compute-Wait với Dự báo Thời lượng Thực tế, Hybrid Star-Wait và Độ nhạy Chi phí Preemption"
    r2.font.name = "Arial"
    r2.font.size = Pt(20)
    r2.font.color.rgb = RGBColor(0x93, 0xC5, 0xFD)

    p3 = tf.add_paragraph()
    r3 = p3.add_run()
    r3.text = "Học phần: Các chuyên đề trong mạng máy tính và truyền thông dữ liệu  |  Dữ liệu: Helios Venus & Microsoft Philly  |  11/2026"
    r3.font.name = "Arial"
    r3.font.size = Pt(13)
    r3.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    # Bottom metric cards on Slide 1
    cards = [
        ("Hình 7–16", "Tái lập toàn diện", "Khoảng cách <= 9,1e-9 trên đa số hình"),
        ("65.912 job GPU", "Helios Venus thật", "Trích xuất đặc trưng nhân quả 100%"),
        ("71,3–75,1% Oracle", "CatBoost-Tweedie", "Không cần preemption, vượt Resource-Wait"),
        ("-27% đến -56%", "Hybrid Star-Wait", "Cắt giảm preemption, thắng Star-Wait ở +2% JCT"),
    ]
    for idx, (big, head, sub) in enumerate(cards):
        cx = 0.8 + idx * 3.02
        _add_card(s1, cx, 5.15, 2.82, 1.65, RGBColor(0x1E, 0x29, 0x3B), RGBColor(0x33, 0x41, 0x55))
        tb_c = s1.shapes.add_textbox(Inches(cx + 0.16), Inches(5.28), Inches(2.5), Inches(1.4))
        tf_c = tb_c.text_frame
        tf_c.word_wrap = True
        pa = tf_c.paragraphs[0]
        ra = pa.add_run()
        ra.text = big
        ra.font.name = "Arial"
        ra.font.size = Pt(19)
        ra.font.bold = True
        ra.font.color.rgb = RGBColor(0x38, 0xBD, 0xF8)
        pb = tf_c.add_paragraph()
        rb = pb.add_run()
        rb.text = head
        rb.font.name = "Arial"
        rb.font.size = Pt(12)
        rb.font.bold = True
        rb.font.color.rgb = C_WHITE
        pc = tf_c.add_paragraph()
        rc = pc.add_run()
        rc.text = sub
        rc.font.name = "Arial"
        rc.font.size = Pt(10.5)
        rc.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    # Slide 2: Paper contributions
    s2 = prs.slides.add_slide(blank)
    _set_slide_bg(s2)
    _add_header(s2, "Bài báo Starburst (USENIX ATC 2024): Bối cảnh & Đóng góp", "Tổng quan", 2)
    _add_card(s2, 0.55, 1.25, 5.95, 5.75)
    _add_bullets(s2, 0.78, 1.45, 5.5, 5.3, "Cơ chế lập lịch Hybrid Cloud", [
        ("Bài toán: ", "Quyết định thời gian chờ nội bộ trước khi offload job lên cloud nhằm giảm chi phí thuê cloud nhưng giữ JCT trong ngưỡng P%."),
        ("Compute-Wait (Mục 4.1): ", "Thời gian chờ tỷ lệ với chi phí cloud dự kiến: resource_weight × thời lượng ước tính."),
        ("Star-Wait / No-TE (Mục 4.1): ", "Không cần dự báo thời lượng; đẩy lên cloud ngay và preempt job > 15 phút quay về hàng đợi nội bộ."),
        ("Out-of-Order (Mục 4.2): ", "Duyệt qua job lớn đang kẹt đầu hàng để cấp chỗ cho job nhỏ phía sau, triệt tiêu Head-of-Line blocking."),
    ], C_BLUE, 13)
    _add_card(s2, 6.8, 1.25, 5.98, 5.75)
    _add_bullets(s2, 7.03, 1.45, 5.52, 5.3, "Kết quả đạt được trong bài báo", [
        ("Ngân sách chờ P (Mục 4.3): ", "B = (P/100) × T × N giúp quy đổi trực tiếp sang siêu tham số alpha / beta."),
        ("Cụm thật 32 GPU (Bảng 3, s=0,75): ", "Giảm 80% chi phí cloud với JCT tăng 5,7% (No-TE giảm 78%, JCT tăng 11,4%)."),
        ("Mô phỏng Helios 48–80 node (Hình 7): ", "Ở tải 0,6 <= s < 1, tiết kiệm 54,3–91,3% chi phí với JCT tăng tối đa 5,3%."),
        ("Tối ưu MILP (Bảng 4): ", "Hiệu quả của Starburst bám sát nghiệm MILP lý tưởng trong khoảng 5%."),
    ], C_EMERALD, 13)

    # Slide 3: Two research gaps
    s3 = prs.slides.add_slide(blank)
    _set_slide_bg(s3)
    _add_header(s3, "Hai khoảng trống khoa học chưa được đánh giá sâu", "Đặt vấn đề", 3)
    _add_card(s3, 0.55, 1.3, 5.95, 5.65)
    _add_bullets(s3, 0.78, 1.5, 5.5, 5.2, "1. Dự báo thời lượng: Thực tế vs Phụ lục A.6", [
        ("Bài báo: ", "Hình 7–16 dùng thời lượng thật; cụm thật chạy thử offline 1 epoch (sai số 13%, phải biết trước mô hình/epoch)."),
        ("Phụ lục A.6 (Hình 19): ", "Chỉ cộng nhiễu Gaussian đối xứng N(t, e*t), giữ nguyên kỳ vọng trung bình bằng t thật."),
        ("Thực tế lúc nộp job: ", "Phân phối Helios có đuôi cực dài -> dự báo thông thường bị co đuôi nặng ở nhóm job đắt nhất."),
    ], C_BLUE, 13)
    _add_card(s3, 6.8, 1.3, 5.98, 5.65)
    _add_bullets(s3, 7.03, 1.5, 5.52, 5.2, "2. Giả định Preemption miễn phí của Star-Wait", [
        ("Cơ chế Star-Wait: ", "Chạy 15 phút trên cloud rồi preempt quay lại cụm nội bộ mà không tính thời gian checkpoint/restart hay truyền trạng thái."),
        ("Tần suất cao: ", "Trên tập test 64 node, Star-Wait thực hiện tới 520–579 lần preemption."),
        ("Hệ quả: ", "Nếu job không hỗ trợ checkpoint hoặc mỗi lần preempt tốn 5–15 phút overhead, lợi thế của Star-Wait sẽ suy giảm ra sao?"),
    ], C_AMBER, 13)

    # Slide 4: Reproduction overview table
    s4 = prs.slides.add_slide(blank)
    _set_slide_bg(s4)
    _add_header(s4, "Tổng quan Tái lập Thực nghiệm Bài báo (Hình 7–16)", "Tái lập", 4)
    _add_styled_table(
        s4, 0.55, 1.25, 12.23, 5.75,
        ["Nhóm Hình", "Cấu hình đã chạy", "Khoảng cách hình học 2D max", "Trạng thái đối chiếu với PDF bài báo"],
        [
            ["Hình 7 (Helios / Philly)", "160 cấu hình (170k job) / 32 mức node", "5,20e-9 / 4,74e-9", "Trùng khớp; Helios 64 node: -67,45% cost, +1,95% JCT"],
            ["Hình 8 (Philly / Helios)", "80/80 Philly & 73/73 Helios (300k job)", "2,97e-9 / 1,16e-2", "Audit 153 ckpt (<=6,68e-12h); Helios còn lệch vài điểm No-TE"],
            ["Hình 9 (Waiting Policies)", "156/156 cấu hình (300k job)", "7,42e-9", "Trùng khớp đường cong tiết kiệm & JCT"],
            ["Hình 10a / 10b (Pareto & OO)", "88/88 & 74/74 cấu hình (300k job)", "2,98e-3 / 8,63e-2", "10b còn lệch chuẩn hóa tại Star-Wait (0,2, No-OO)"],
            ["Hình 11 (Ablate OO)", "224/224 cấu hình (83.154 job Philly)", "7,93e-9", "Trùng khớp hoàn toàn hai nhánh OO và No-OO"],
            ["Hình 12 (P90 / P99)", "96/96 cấu hình (4 panel)", "0,00 – 6,73e-9", "Trùng tọa độ vector với bài báo"],
            ["Hình 13 (Helios / Philly)", "56/56 & 53/53 cấu hình", "4,88e-9 / 4,30e-2", "Helios trùng khớp; Philly No-TE còn lệch ở vài đỉnh"],
            ["Hình 14–16 (DG, CV, Invariance)", "192 + 208 + 200+ cấu hình", "4,72e-9 – 9,10e-9", "Trùng khớp cả Data Gravity, Burstiness và OO invariance"],
        ],
        font_size=11,
    )

    # Slide 5: Overlays I
    s5 = prs.slides.add_slide(blank)
    _set_slide_bg(s5)
    _add_header(s5, "Bằng chứng Tái lập I: Hình 7 (End2End) & Hình 8 (Pareto)", "Tái lập", 5)
    _add_card(s5, 0.5, 1.22, 6.0, 5.85)
    _add_image_fit(s5, "overlay_fig07_helios.png", 0.6, 1.32, 5.8, 5.6, "Hình 7 Helios: nét liền local trùng đường đứt bài báo (5,20e-9)")
    _add_card(s5, 6.8, 1.22, 6.0, 5.85)
    _add_image_fit(s5, "overlay_fig08_philly.png", 6.9, 1.32, 5.8, 5.6, "Hình 8 Philly Pareto 80/80 cấu hình: trùng khớp (2,97e-9)")

    # Slide 6: Overlays II
    s6 = prs.slides.add_slide(blank)
    _set_slide_bg(s6)
    _add_header(s6, "Bằng chứng Tái lập II: Hình 9, 11, 14 & 16", "Tái lập", 6)
    imgs6 = [
        ("overlay_fig09_waiting.png", "Hình 9: Waiting Policies (7,42e-9)"),
        ("overlay_fig11_oo.png", "Hình 11: Out-of-Order (7,93e-9)"),
        ("overlay_fig14_gravity.png", "Hình 14: Data Gravity +15m (5,64e-9)"),
        ("overlay_fig16_sched.png", "Hình 16: Queueing Invariance (4,72e-9)"),
    ]
    positions = [(0.5, 1.18), (6.75, 1.18), (0.5, 4.25), (6.75, 4.25)]
    for (img_n, cap), (lx, ty) in zip(imgs6, positions):
        _add_card(s6, lx, ty, 6.05, 2.95)
        _add_image_fit(s6, img_n, lx + 0.1, ty + 0.08, 5.85, 2.8, cap)

    # Slide 7: Helios Venus analysis
    s7 = prs.slides.add_slide(blank)
    _set_slide_bg(s7)
    _add_header(s7, "Phân tích Trace Helios Venus (65.912 job GPU COMPLETED)", "Dữ liệu", 7)
    _add_card(s7, 0.55, 1.3, 6.1, 5.6)
    _add_bullets(s7, 0.8, 1.5, 5.6, 5.2, "Phát hiện chính về cấu trúc workload", [
        ("Số GPU không suy ra được runtime: ", "Spearman(GPU, runtime) = 0,0483 (Pearson = 0,0761)."),
        ("Cùng 1 GPU + 1 CPU + 1 node (34.090 job): ", "P10 = 38 giây, trung vị = 4 phút 27 giây, P90 = 3 giờ 23 phút."),
        ("Phân bố GPU-giờ cực lệch phải: ", "1% job nặng nhất chiếm 61,3% tổng GPU-giờ; 5% chiếm 88,8%; 10% chiếm 96,4%."),
        ("Tách thời gian nhân quả: ", "Train (39.547), Validation (13.182), Test (13.183); tại lúc nộp chỉ thấy job đã end_time < submit_time."),
    ], C_BLUE, 13)
    _add_card(s7, 6.9, 1.3, 5.88, 5.6)
    _add_styled_table(
        s7, 7.1, 1.65, 5.48, 4.8,
        ["Phân vị / Nhóm", "Chỉ số Helios Venus", "Ý nghĩa cho Starburst"],
        [
            ["Tổng số job GPU", "65.912 COMPLETED", "Chia 60/20/20 theo thời gian"],
            ["Trung vị / TB runtime", "4,42 phút / 2,77 giờ", "Độ lệch đuôi rất lớn (~37x)"],
            ["Spearman(GPU, time)", "0,0483", "Resource-Wait thiếu tin runtime"],
            ["Top 1% / Top 10% job", "61,3% / 96,4% GPU-h", "Bắt trúng đuôi quyết định cost"],
            ["Phân loại >15m (user)", "AUC 0,786 vs RF 0,793", "Lịch sử đơn giản đã có tín hiệu"],
        ],
        font_size=11.5,
    )

    # Slide 8: Lessons from earlier explorations
    s8 = prs.slides.add_slide(blank)
    _set_slide_bg(s8)
    _add_header(s8, "Tổng kết các hướng khảo sát mở rộng trước đó", "Bài học", 8)
    _add_styled_table(
        s8, 0.55, 1.25, 12.23, 5.75,
        ["Hướng thử nghiệm", "Cài đặt", "Kết quả đo được", "Lý do không chọn làm cải tiến chính"],
        [
            ["REINFORCE & PPO (v1/v2)", "MLP 16–240 chiều, 96 ep", "Giảm total wait (50 vs 460m), tăng wasted wait (45 vs 17m)", "Credit assignment trễ toàn episode, không rút makespan"],
            ["PPO Placement (100k/longer)", "Chọn first/best/worst-fit", "158,70m JCT vs best-fit 158,46m; best-fit median -0,03%", "Hội tụ về heuristic, lợi ích placement không ổn định"],
            ["PCN-inspired (CANDARW'25)", "Conditional imitation", "Chọn alpha=0 tới 83,35%; chi phí tăng +135,7% vs CW", "Thiếu cập nhật return-to-go & replay diversity"],
            ["Eva Cloud Packing/Reuse", "Catalog VM cloud 1–8 GPU", "Rightsizing giảm 9,1–12,2%; reuse chỉ thêm <0,01%", "Ngoài phạm vi mô hình chi phí của bài báo"],
            ["Clef-Flash LLM API", "240 job test Helios", "Ít cloud job (101 vs 117) nhưng cost 2776,8 vs 2771,9", "Cloud wait tăng 91,0 vs 4,43m; chưa vượt quy tắc"],
        ],
        font_size=11.5,
    )

    # Slide 9: Experimental design for main extension
    s9 = prs.slides.add_slide(blank)
    _set_slide_bg(s9)
    _add_header(s9, "Thiết kế Nghiên cứu Chính: Dự báo Thực tế & Hybrid Star-Wait", "Phương pháp", 9)
    _add_card(s9, 0.55, 1.28, 5.95, 5.7)
    _add_bullets(s9, 0.78, 1.48, 5.5, 5.3, "1. Dự báo nhân quả lúc nộp job", [
        ("Chống rò rỉ tuyệt đối: ", "Min-heap end_time < submit_time; loại 64 (val) & 59 (test) job vượt biên; pass 7/7 unit tests."),
        ("Không AI: ", "Hist-Median (trung vị phân cấp) và Hist-Mean (trung bình làm trơn m=20 chọn trên validation)."),
        ("CatBoost (3 hàm mất mát): ", "CatBoost-Log (RMSE log1p), CatBoost-Q80 (Quantile 0.8), CatBoost-Tweedie (p=1.5 trên giờ)."),
        ("Đối chứng bài báo: ", "Oracle, Gaussian e=50% / 100% (Phụ lục A.6), Resource-Wait, Star-Wait, Constant-Wait."),
    ], C_BLUE, 12.5)
    _add_card(s9, 6.8, 1.28, 5.98, 5.7)
    _add_bullets(s9, 7.03, 1.48, 5.52, 5.3, "2. Cải tiến Hybrid Star-Wait & Độ nhạy Overhead", [
        ("Ý tưởng: ", "Giữ lưới an toàn preempt sau 15 phút của Star-Wait, nhưng nếu dự báo > 15 phút thì gán trước Compute-Wait ngay khi nộp."),
        ("Hai biến thể: ", "Hybrid Star-Wait + Hist-Mean (Không cần AI) và Hybrid Star-Wait + CatBoost (Q80 / Tweedie)."),
        ("Đo độ nhạy Preemption: ", "Thử nghiệm overhead checkpoint/restart 0 / 5 / 10 / 15 phút cho mỗi lần preempt cloud về cụm."),
        ("Nguyên tắc công bằng: ", "Mọi tỷ lệ init_ratio và điểm vận hành +5% JCT đều chốt trên validation trước khi chạy test."),
    ], C_EMERALD, 12.5)

    # Slide 10: fig3 diagnostics
    s10 = prs.slides.add_slide(blank)
    _set_slide_bg(s10)
    _add_header(s10, "Hiệu ứng Co đuôi: Vì sao Phụ lục A.6 quá lạc quan?", "Phân tích", 10)
    _add_card(s10, 0.55, 1.2, 12.23, 4.65)
    _add_image_fit(s10, "fig3_real_vs_a6_diagnostics.png", 0.7, 1.28, 11.93, 4.45)
    _add_card(s10, 0.55, 6.0, 12.23, 1.15, RGBColor(0xEF, 0xF6, 0xFF), RGBColor(0x93, 0xC5, 0xFD))
    _add_bullets(s10, 0.75, 6.07, 11.8, 1.0, "Kết luận từ biểu đồ decile:", [
        ("Decile 10 (TB thật 1.549,8m): ", "Gaussian e=50% đạt 1.557,7m (bắt 94,9% GPU-h top-10%), trong khi CatBoost-Log co còn 134,5m và Hist-Median còn 286,3m."),
        ("CatBoost-Tweedie & Q80: ", "Giữ đuôi phải tốt nhất trong nhóm thực tế (521,4m & 629,7m; bắt 74,1% & 73,4% GPU-hours top-10%)."),
    ], C_BLUE, 11.5)

    # Slide 11: fig1 Pareto
    s11 = prs.slides.add_slide(blank)
    _set_slide_bg(s11)
    _add_header(s11, "Kết quả Pareto 64 node (Test, s=0,911): Vai trò của Tweedie", "Kết quả chính", 11)
    _add_card(s11, 0.55, 1.2, 7.65, 5.85)
    _add_image_fit(s11, "fig1_pareto_64nodes.png", 0.65, 1.28, 7.45, 5.65)
    _add_card(s11, 8.4, 1.2, 4.38, 5.85)
    _add_bullets(s11, 8.6, 1.38, 4.0, 5.45, "So sánh ở +2% / +5% JCT", [
        ("Oracle: ", "58,6% / 82,1% (100% Oracle)."),
        ("Gaussian e=50% (A.6): ", "51,8% / 73,6% (~89% Oracle)."),
        ("CatBoost-Tweedie (0 preempt): ", "44,1% / 58,5% (75,1% / 71,3% Oracle) — vượt Resource-Wait (36,0% / 48,7%)."),
        ("Hist-Median & CatBoost-Log: ", "14,5%/25,6% & 25,8%/40,5% — thua Resource-Wait."),
        ("Hybrid Star-Wait + Tweedie: ", "45,0% (+2% JCT, vượt Star-Wait 44,1%) & 63,9% (+5% JCT)."),
    ], C_EMERALD, 12)

    # Slide 12: fig2 Load sweep
    s12 = prs.slides.add_slide(blank)
    _set_slide_bg(s12)
    _add_header(s12, "Quét tải 32–112 node (Validation-Calibrated) & Giảm Preemption", "Tổng quát hóa", 12)
    _add_card(s12, 0.55, 1.2, 12.23, 4.55)
    _add_image_fit(s12, "fig2_load_sweep.png", 0.65, 1.26, 12.03, 4.4)
    _add_card(s12, 0.55, 5.9, 12.23, 1.25, RGBColor(0xEC, 0xFD, 0xF5), RGBColor(0x6E, 0xE7, 0xB7))
    _add_bullets(s12, 0.75, 5.97, 11.8, 1.1, "Hiệu quả ổn định qua dải tải khi không chỉnh tham số trên Test:", [
        ("Tải cao đến trung bình (48–80 node): ", "CatBoost-Tweedie (0 preemption) vượt Star-Wait ở 48 node (30,9% vs 26,0%), 56 node (38,7% vs 32,2%), 64 node (55,8% vs 51,0%), 72 node (70,2% vs 64,3%) và 80 node (78,8% vs 77,6%)."),
        ("Cắt giảm preemption: ", "Hybrid Star-Wait + Hist-Mean (Không AI) giảm 32–56% preemption; Hybrid + Tweedie giảm 11–28% ở vùng tải 40–80 node."),
    ], C_EMERALD, 11.5)

    # Slide 13: fig4 Preemption sensitivity
    s13 = prs.slides.add_slide(blank)
    _set_slide_bg(s13)
    _add_header(s13, "Độ nhạy Chi phí Preemption/Checkpoint (0–15 phút)", "Đóng góp mới", 13)
    _add_card(s13, 0.55, 1.2, 12.23, 4.55)
    _add_image_fit(s13, "fig4_preemption_sensitivity.png", 0.65, 1.28, 12.03, 4.4)
    _add_card(s13, 0.55, 5.9, 12.23, 1.25, RGBColor(0xFF, 0xF7, 0xED), RGBColor(0xFD, 0xBA, 0x74))
    _add_bullets(s13, 0.75, 5.97, 11.8, 1.1, "Ranh giới định lượng vượt Star-Wait gốc:", [
        ("Tại +2% JCT: ", "Star-Wait giảm từ 44,1% (0m) -> 41,1% (5m) -> 42,7% (10m) -> 39,2% (15m). Hybrid Star-Wait + Tweedie thắng ở cả 4 mức (45,0% -> 41,9%)."),
        ("Điểm giao cắt không preemption: ", "Compute-Wait + CatBoost-Tweedie (44,1% bất biến) vượt Star-Wait ở mọi overhead >= 5 phút (hơn tới +4,9 đpt tại 15 phút)."),
    ], C_AMBER, 11.5)

    # Slide 14: Deep Gap 1A (Mechanism & Power-Law)
    s14_g1 = prs.slides.add_slide(blank)
    _set_slide_bg(s14_g1)
    _add_header(s14_g1, "Khoảng trống 1A: Chứng minh cơ chế Co đuôi & Hiệu chỉnh Power-Law", "Kiểm chứng sâu", 14)
    _add_card(s14_g1, 0.55, 1.2, 12.23, 4.55)
    _add_image_fit(s14_g1, "fig5_gap1_mechanism_and_power.png", 0.65, 1.26, 12.03, 4.42)
    _add_card(s14_g1, 0.55, 5.88, 12.23, 1.28, RGBColor(0xEF, 0xF6, 0xFF), RGBColor(0x93, 0xC5, 0xFD))
    _add_bullets(s14_g1, 0.75, 5.95, 11.8, 1.15, "Cơ chế gốc rễ và hiệu chỉnh nhân quả (Helios 64n):", [
        ("Spearman = 1,000 vẫn mất 17,7 đpt: ", "lognormal_unbiased giữ 94,5% Oracle (77,5%) trong khi co t^0.3 và 0,25t+0,75mu tụt xuống 64,9% và 64,4%."),
        ("Power-Law (g=1,6 chọn trên val): ", "Nâng CatBoost-Tweedie lên 36,0% ở +1% JCT (+7,6 đpt) và 62,2% ở +5% JCT (75,8% Oracle); RMSEWithUncertainty đạt 45,2%."),
    ], C_BLUE, 11.5)

    # Slide 15: Deep Gap 1B (Philly Cross-Trace)
    s15_ph = prs.slides.add_slide(blank)
    _set_slide_bg(s15_ph)
    _add_header(s15_ph, "Khoảng trống 1B: Kiểm chứng chéo trên Microsoft Philly (83.140 job, 36 node)", "Tổng quát hóa", 15)
    _add_card(s15_ph, 0.55, 1.2, 12.23, 4.55)
    _add_image_fit(s15_ph, "fig6_philly_cross_trace.png", 0.65, 1.26, 12.03, 4.42)
    _add_card(s15_ph, 0.55, 5.88, 12.23, 1.28, RGBColor(0xEC, 0xFD, 0xF5), RGBColor(0x6E, 0xE7, 0xB7))
    _add_bullets(s15_ph, 0.75, 5.95, 11.8, 1.15, "Tổng quát hóa đa trace (36 node, tải s=0,912; 100/100 check không rò rỉ):", [
        ("CatBoost-Tweedie tiếp tục dẫn đầu: ", "Đạt 12,8% (+2% JCT) / 20,2% (+5% JCT), giữ 80,7% / 72,9% Oracle (sát với 75,1% / 71,3% trên Helios) và vượt Star-Wait +5,3 đpt."),
        ("Ghi nhận minh bạch: ", "Hist-Median trên Philly ít co đuôi hơn Helios (19,3% vs 14,9% của Star-Wait); biến thể Selective Hybrid (17,5–17,6%) thắng Star-Wait nhưng sau Tweedie thuần."),
    ], C_EMERALD, 11.5)

    # Slide 16: Deep Gap 2A & 2B (Visual)
    s16_g2 = prs.slides.add_slide(blank)
    _set_slide_bg(s16_g2)
    _add_header(s16_g2, "Khoảng trống 2: Cổng chi phí chọn lọc & Stress Test Preemption thực tế", "Cải tiến 2", 16)
    _add_card(s16_g2, 0.55, 1.2, 12.23, 4.55)
    _add_image_fit(s16_g2, "fig7_gap2_realistic_preemption.png", 0.65, 1.26, 12.03, 4.42)
    _add_card(s16_g2, 0.55, 5.88, 12.23, 1.28, RGBColor(0xFF, 0xF7, 0xED), RGBColor(0xFD, 0xBA, 0x74))
    _add_bullets(s16_g2, 0.75, 5.95, 11.8, 1.15, "Selective Hybrid (Cổng top-10% est_cost) + Stress Test:", [
        ("Giảm kích hoạt 8x: ", "Hist-Mean giảm từ 79,9% -> 9,4% (+11,9 đpt ở +2% JCT lên 44,3%); Tweedie giảm 69,4% -> 9,0% đạt đỉnh 47,23% ở +2% JCT (80,5% Oracle, +3,1 đpt vs Star-Wait)."),
        ("Non-Preemptible & Overhead GPU: ", "Star-Wait sụp về 0 từ >=75% non-preemptible hoặc overhead nặng 48n (4,5% vs Tweedie 20,8%), trong khi Selective Hybrid & Tweedie giữ ổn định."),
    ], C_AMBER, 11.5)

    # Slide 17: Deep Gap 2B Table
    s17_tb = prs.slides.add_slide(blank)
    _set_slide_bg(s17_tb)
    _add_header(s17_tb, "Bảng đối chứng Stress Test: Non-Preemptible & Overhead tỷ lệ GPU", "Định lượng 2B", 17)
    _add_styled_table(
        s17_tb, 0.55, 1.25, 12.23, 5.75,
        ["Kịch bản Stress Test (Helios Test)", "Star-Wait (No-TE)", "Sel-Hyb Hist (No-AI)", "Sel-Hyb Tweedie", "CB-Tweedie (0 pre)"],
        [
            ["Non-preemptible 0% (+2% JCT, 64n)", "44,1%", "44,3%", "47,2%", "44,1%"],
            ["Non-preemptible 25% (+2% JCT, 64n)", "35,2%", "40,9%", "46,4%", "44,1%"],
            ["Non-preemptible 50% (+2% JCT, 3-seed)", "23,7% (sập ở seed 123)", "37,4 ± 7,3%", "45,3 ± 1,8%", "44,1%"],
            ["Non-preemptible 75% / 100% (+2% JCT)", "Không đạt +2% / 0%", "29,5% / 34,7%", "44,4% / 45,9%", "44,1% (bất biến)"],
            ["Overhead 2m+1m/GPU (48n, +2% / +5% JCT)", "6,7% / 12,6%", "4,2% / 13,3%", "8,1% / 12,6%", "13,4% / 20,8%"],
            ["Overhead 5m+2m/GPU (48n, +2% / +5% JCT)", "0,0% / 4,5%", "0,0% / 7,5%", "0,5% / 9,2%", "13,4% / 20,8% (4,6x)"],
            ["Overhead 5m+2m/GPU (64n, +2% / +5% JCT)", "25,3% / 43,3%", "28,2% / 55,2%", "29,2% / 45,7%", "42,6% / 57,0% (+17,3pp)"],
            ["Overhead 5m+2m/GPU (80n, +2% JCT)", "81,8%", "88,5%", "91,6% (+9,8pp)", "92,5% (+10,7pp)"],
        ],
        font_size=11,
    )

    # Slide 18: Recommendations & limitations
    s14 = prs.slides.add_slide(blank)
    _set_slide_bg(s14)
    _add_header(s14, "Khuyến nghị Triển khai Thực tế & Giới hạn Nghiên cứu", "Thảo luận", 18)
    _add_card(s14, 0.55, 1.3, 5.95, 5.65)
    _add_bullets(s14, 0.78, 1.5, 5.5, 5.2, "Khuyến nghị theo hạ tầng cụm", [
        ("Không hỗ trợ checkpoint / non-preemptible cao: ", "Dùng Compute-Wait + CatBoost-Tweedie (0 preempt; giữ 71–75% Oracle Helios, 73–81% Philly) hoặc Selective Hybrid + Tweedie (47,2% ở +2% JCT)."),
        ("Có checkpoint nhưng overhead >= 5m (tải 48–64n): ", "CatBoost-Tweedie & Selective Hybrid vượt Star-Wait tới +13,7 đến +17,3 đpt ở overhead 5m+2m/GPU."),
        ("Không dùng AI & muốn giảm tải preemption: ", "Selective Hybrid + Hist-Mean (top 10%) tăng +11,9 đpt ở +2% JCT lên 44,3% (vượt Star-Wait)."),
    ], C_EMERALD, 12.2)
    _add_card(s14, 6.8, 1.3, 5.98, 5.65)
    _add_bullets(s14, 7.03, 1.5, 5.52, 5.2, "Giới hạn minh bạch cần lưu ý", [
        ("Dữ liệu COMPLETED / Pass: ", "Splits Helios và Philly lọc job hoàn thành trên cụm khởi tạo trống (warmup 1.000 job)."),
        ("Thiếu metadata chương trình: ", "Trace không có tên mô hình, batch size hay số epoch."),
        ("Phạm vi thử nghiệm bổ sung: ", "Power-Law tăng mạnh trên Helios (+7,6 đpt ở +1%) nhưng trung tính trên Philly; cần kiểm tra phân phối trước khi bật gamma > 1."),
    ], C_AMBER, 12.2)

    # Slide 19: Conclusion
    s15 = prs.slides.add_slide(blank)
    _set_slide_bg(s15, C_NAVY)
    _add_header(s15, "Tổng kết & Tái lập Toàn bộ Thực nghiệm", "Kết thúc", 19)
    _add_card(s15, 0.65, 1.35, 12.03, 3.65, RGBColor(0x1E, 0x29, 0x3B), RGBColor(0x33, 0x41, 0x55))
    tb15 = s15.shapes.add_textbox(Inches(0.95), Inches(1.55), Inches(11.4), Inches(3.25))
    tf15 = tb15.text_frame
    tf15.word_wrap = True
    items15 = [
        ("1. Tái lập gốc (Hình 7–16): ", "Khoảng cách <= 9,1e-9 với PDF trên đa số hình; ghi nhận minh bạch các điểm lệch nhỏ."),
        ("2. Cơ chế Khoảng trống 1 & Tổng quát hóa Philly: ", "Chứng minh co biên độ đuôi làm mất 17,7 đpt dù Spearman=1; Tweedie giữ ~71–81% Oracle trên cả Helios và Philly."),
        ("3. Cải tiến Selective Hybrid & Stress Test Khoảng trống 2: ", "Cổng top-10% đạt 47,23% ở +2% JCT; vượt trội khi có non-preemptible hoặc overhead GPU."),
    ]
    for idx, (lead, body) in enumerate(items15):
        p = tf15.paragraphs[0] if idx == 0 else tf15.add_paragraph()
        p.space_after = Pt(12)
        r1 = p.add_run()
        r1.text = lead
        r1.font.name = "Arial"
        r1.font.size = Pt(15.5)
        r1.font.bold = True
        r1.font.color.rgb = RGBColor(0x38, 0xBD, 0xF8)
        r2 = p.add_run()
        r2.text = body
        r2.font.name = "Arial"
        r2.font.size = Pt(14.5)
        r2.font.color.rgb = C_WHITE

    _add_card(s15, 0.65, 5.25, 12.03, 1.75, RGBColor(0x1E, 0x29, 0x3B), RGBColor(0x33, 0x41, 0x55))
    tb_cmd = s15.shapes.add_textbox(Inches(0.95), Inches(5.4), Inches(11.4), Inches(1.45))
    tf_cmd = tb_cmd.text_frame
    tf_cmd.word_wrap = True
    pc0 = tf_cmd.paragraphs[0]
    rc0 = pc0.add_run()
    rc0.text = "Kiểm chứng & Tái lập nhanh (10/10 tests pass, repo C:\\Starburst nguyên vẹn 100%):"
    rc0.font.name = "Arial"
    rc0.font.size = Pt(13)
    rc0.font.bold = True
    rc0.font.color.rgb = RGBColor(0x6E, 0xE7, 0xB7)
    pc1 = tf_cmd.add_paragraph()
    rc1 = pc1.add_run()
    rc1.text = "tests/test_pipeline.py & test_deep_gaps.py  |  run_gap1_deep.py  |  run_philly_replication.py  |  run_gap2_deep.py"
    rc1.font.name = "Consolas"
    rc1.font.size = Pt(11.2)
    rc1.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    DELIV_DIR.mkdir(parents=True, exist_ok=True)
    prs.save(PPTX_PATH)
    print("Saved PPTX ->", PPTX_PATH)


if __name__ == "__main__":
    main()
