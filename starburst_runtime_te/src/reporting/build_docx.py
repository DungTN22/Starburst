"""Build VNU-UET Vietnamese course-report Word (.docx) matching report_uet/main.tex style and content."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import List, Optional

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import (  # noqa: E402
    ASSETS_A4_DIR as ASSETS_DIR,
    DELIVERABLES_DIR as DELIV_DIR,
    PROJECT_ROOT as BASE_DIR,
    REPORT_UET_DIR as UET_DIR,
)
DOCX_PATH = DELIV_DIR / "Bao_cao_Starburst_Tai_lap_va_Cai_tien.docx"

FONT_MAIN = "Times New Roman"
BLACK = RGBColor(0x00, 0x00, 0x00)


def _apply_rfonts(rpr, font_name: str = FONT_MAIN) -> None:
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), font_name)


def _set_run_font(
    run,
    size_pt: Optional[float] = 13.0,
    bold: Optional[bool] = None,
    italic: Optional[bool] = None,
    color: Optional[RGBColor] = BLACK,
    font_name: str = FONT_MAIN,
) -> None:
    run.font.name = font_name
    _apply_rfonts(run._r.get_or_add_rPr(), font_name)
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _set_style_font(style, font_name: str = FONT_MAIN, size_pt: float = 13.0) -> None:
    style.font.name = font_name
    _apply_rfonts(style._element.get_or_add_rPr(), font_name)
    style.font.size = Pt(size_pt)
    style.font.color.rgb = BLACK


def _add_field(p, field_name: str, size_pt: float = 11.0) -> None:
    run = p.add_run()
    _set_run_font(run, size_pt=size_pt)
    fld_begin = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instr = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> {field_name} </w:instrText>')
    fld_sep = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    fld_end = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)


def _set_cell_margins(cell, top: int = 65, bottom: int = 65, left: int = 100, right: int = 100) -> None:
    tc_mar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        "</w:tcMar>"
    )
    cell._tc.get_or_add_tcPr().append(tc_mar)


def _set_full_grid_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
        '<w:left w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
        '<w:right w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _set_borderless(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:bottom w:val="none"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _export_uet_logo() -> Optional[Path]:
    logo_pdf = UET_DIR / "UET logo.pdf"
    logo_png = UET_DIR / "uet_logo_tmp.png"
    if logo_pdf.exists():
        import fitz

        d = fitz.open(logo_pdf)
        d[0].get_pixmap(dpi=240, alpha=True).save(logo_png)
        return logo_png
    return None


def _add_cover(doc: Document, logo_png: Optional[Path], is_subcover: bool) -> None:
    if is_subcover:
        doc.add_page_break()

    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="double" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="double" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:left w:val="double" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:right w:val="double" w:sz="12" w:space="0" w:color="000000"/>'
        "</w:tblBorders>"
    )
    tbl._tbl.tblPr.append(borders)
    cell = tbl.rows[0].cells[0]
    _set_cell_margins(cell, top=360, bottom=360, left=360, right=360)

    def c_para(txt: str, sz: float, bold: bool = True, sb: float = 2, sa: float = 4, align=WD_ALIGN_PARAGRAPH.CENTER) -> None:
        p = cell.add_paragraph() if len(cell.paragraphs[0].text) > 0 or len(cell.paragraphs) > 1 or len(cell.paragraphs[0].runs) > 0 else cell.paragraphs[0]
        p.alignment = align
        p.paragraph_format.space_before = Pt(sb)
        p.paragraph_format.space_after = Pt(sa)
        p.paragraph_format.line_spacing = 1.25
        r = p.add_run(txt)
        _set_run_font(r, size_pt=sz, bold=bold)

    c_para("ĐẠI HỌC QUỐC GIA HÀ NỘI", 12.0, True, 4, 2)
    c_para("TRƯỜNG ĐẠI HỌC CÔNG NGHỆ", 12.0, True, 0, 20)

    if not is_subcover and logo_png is not None and logo_png.exists():
        lp = cell.add_paragraph()
        lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        lp.paragraph_format.space_before = Pt(12)
        lp.paragraph_format.space_after = Pt(18)
        lp.add_run().add_picture(str(logo_png), width=Inches(1.15))

    c_para("[Họ và tên sinh viên / Nhóm thực hiện]", 14.0, True, 18 if not is_subcover else 36, 26)
    c_para(
        "TÁI LẬP, PHÂN TÍCH VÀ CẢI TIẾN\nBỘ LẬP LỊCH STARBURST TRÊN\nMÔI TRƯỜNG ĐÁM MÂY LAI",
        16.0,
        True,
        16,
        36,
    )
    c_para("BÁO CÁO MÔN HỌC", 14.0, True, 18, 6)
    c_para("Học phần: Các chuyên đề trong Mạng máy tính và Truyền thông dữ liệu", 13.0, True, 2, 34)
    if is_subcover:
        c_para(
            "Giảng viên hướng dẫn: TS. Dương Lê Minh",
            14.0,
            True,
            18,
            56,
            align=WD_ALIGN_PARAGRAPH.LEFT,
        )
    else:
        c_para("", 12.0, False, 30, 30)
    c_para("HÀ NỘI – 2026", 12.0, True, 42, 4)


def _add_preamble_heading(doc: Document, title: str, centered: bool = True, size_pt: float = 13.0, page_break: bool = True) -> None:
    doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if centered else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(18)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    _set_run_font(r, size_pt=size_pt, bold=True)


def _add_chapter(doc: Document, title: str, numbered: bool = True) -> None:
    doc.add_page_break()
    h = doc.add_heading("", level=1)
    h.paragraph_format.space_before = Pt(0)
    h.paragraph_format.space_after = Pt(8)
    h.paragraph_format.keep_with_next = True
    r = h.add_run(title)
    _set_run_font(r, size_pt=16.0, bold=True)


def _add_section(doc: Document, text: str) -> None:
    h = doc.add_heading("", level=2)
    h.paragraph_format.space_before = Pt(14)
    h.paragraph_format.space_after = Pt(4)
    h.paragraph_format.keep_with_next = True
    r = h.add_run(text)
    _set_run_font(r, size_pt=14.0, bold=True)


def _add_subsection(doc: Document, text: str) -> None:
    h = doc.add_heading("", level=3)
    h.paragraph_format.space_before = Pt(10)
    h.paragraph_format.space_after = Pt(3)
    h.paragraph_format.keep_with_next = True
    r = h.add_run(text)
    _set_run_font(r, size_pt=13.0, bold=True)


_MATH_INLINE_SUBS = {
    "A_1": ("A", "1", True),
    "A_2": ("A", "2", True),
    "CV_thật": ("CV", "thật", False),
    "Delta_ovh": ("Δ", "ovh", False),
    "Δ_ovh": ("Δ", "ovh", False),
    "GPUs_j": ("GPUs", "j", False),
    "JCT_j": ("JCT", "j", False),
    "T_max": ("T", "max", True),
    "W_CPU": ("W", "CPU", True),
    "W_GPU": ("W", "GPU", True),
    "W_k": ("W", "k", True),
    "c_j": ("c", "j", True),
    "delta_comm": ("δ", "comm", True),
    "eps_j": ("ε", "j", True),
    "k_i": ("k", "i", True),
    "k_p": ("k", "p", True),
    "kappa_gpu": ("κ", "gpu", True),
    "kappa_j": ("κ", "j", True),
    "mu_cha": ("μ", "cha", True),
    "nodes_j": ("nodes", "j", False),
    "p_dur": ("p", "dur", True),
    "p_nonpreempt": ("p", "nonpreempt", True),
    "r_init": ("r", "init", True),
    "r_jk": ("r", "jk", True),
    "r_j": ("r", "j", True),
    "t_finish": ("t", "finish", True),
    "t_sub": ("t", "sub", True),
    "t_j": ("t", "j", True),
    "w_1": ("w", "1", True),
    "w_2": ("w", "2", True),
    "x_j": ("x", "j", True),
    "α_t": ("α", "t", True),
    "β_r": ("β", "r", True),
    "β_star": ("β", "star", True),
    "ρ_cost": ("ρ", "cost", True),
    "ρ_rt": ("ρ", "rt", True),
    "τ_90": ("τ", "90", True),
    "τ_q": ("τ", "q", True),
    "p_90": ("p", "90", True),
    "p_50": ("p", "50", True),
    "p_95": ("p", "95", True),
    "p_99": ("p", "99", True),
}

_MATH_INLINE_OMATH = {
    "t_hat_j": ("t", "\u0302", "j"),
    "t_hat_X": ("t", "\u0302", "X"),
    "t_hat_Y": ("t", "\u0302", "Y"),
    "t_hat": ("t", "\u0302", ""),
    "C_hat_j": ("C", "\u0302", "j"),
    "mu_hat": ("μ", "\u0302", ""),
    "s_hat": ("s", "\u0302", ""),
    "y_bar": ("y", "\u0304", ""),
}

_INLINE_TOKEN_RE = re.compile(
    r"("
    + "|".join(re.escape(k) for k in sorted(_MATH_INLINE_OMATH, key=len, reverse=True))
    + r"|"
    + "|".join(re.escape(k) for k in sorted(_MATH_INLINE_SUBS, key=len, reverse=True))
    + r"|w\*(?=\()"
    + r"|10\^[−\-]?\d+"
    + r"|t\^0,\d+"
    + r"|sigma\^2"
    + r"|\)\^2"
    + r")"
)


def _inline_omath_accent(base: str, acc: str, sub: str) -> str:
    acc_xml = (
        f'<m:acc><m:accPr><m:chr m:val="{acc}"/></m:accPr>'
        f'<m:e>{_omath_run(base, True)}</m:e></m:acc>'
    )
    if sub:
        inner = f"<m:sSub><m:e>{acc_xml}</m:e><m:sub>{_omath_run(sub, True)}</m:sub></m:sSub>"
    else:
        inner = acc_xml
    return f'<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">{inner}</m:oMath>'


def _add_formatted_runs(
    p,
    text: str,
    size_pt: float = 13.0,
    bold: Optional[bool] = None,
    italic: Optional[bool] = None,
    color: Optional[RGBColor] = BLACK,
) -> None:
    if not text:
        return
    clean = (
        text.replace(">=", "≥")
        .replace("<=", "≤")
        .replace("->", "→")
        .replace("!=", "≠")
    )
    pos = 0
    for m in _INLINE_TOKEN_RE.finditer(clean):
        if m.start() > pos:
            r = p.add_run(clean[pos:m.start()])
            _set_run_font(r, size_pt=size_pt, bold=bold, italic=italic, color=color)
        tok = m.group(0)
        if tok in _MATH_INLINE_OMATH:
            base, acc, sub = _MATH_INLINE_OMATH[tok]
            # Use precomposed Unicode where available (ĉ, ŝ, ȳ) or Cambria Math combining accent
            precomp = {("C", "\u0302"): "Ĉ", ("s", "\u0302"): "ŝ", ("y", "\u0304"): "ȳ"}
            ch = precomp.get((base, acc), base + acc)
            rb = p.add_run(ch)
            _set_run_font(rb, size_pt=size_pt, bold=bold, italic=True, color=color, font_name="Cambria Math")
            if sub:
                rs = p.add_run(sub)
                _set_run_font(rs, size_pt=size_pt, bold=bold, italic=True, color=color)
                rs.font.subscript = True
        elif tok in _MATH_INLINE_SUBS:
            base, sub, base_it = _MATH_INLINE_SUBS[tok]
            rb = p.add_run(base)
            _set_run_font(rb, size_pt=size_pt, bold=bold, italic=(True if italic else base_it), color=color)
            rs = p.add_run(sub)
            _set_run_font(rs, size_pt=size_pt, bold=bold, italic=italic, color=color)
            rs.font.subscript = True
        elif tok == "w*":
            rw = p.add_run("w")
            _set_run_font(rw, size_pt=size_pt, bold=bold, italic=True, color=color)
            rs = p.add_run("*")
            _set_run_font(rs, size_pt=size_pt, bold=bold, italic=italic, color=color)
            rs.font.superscript = True
        elif tok.startswith("10^"):
            exp = tok[3:].replace("-", "−")
            r1 = p.add_run("10")
            _set_run_font(r1, size_pt=size_pt, bold=bold, italic=italic, color=color)
            r2 = p.add_run(exp)
            _set_run_font(r2, size_pt=size_pt, bold=bold, italic=italic, color=color)
            r2.font.superscript = True
        elif tok.startswith("t^"):
            r1 = p.add_run("t")
            _set_run_font(r1, size_pt=size_pt, bold=bold, italic=True, color=color)
            r2 = p.add_run(tok[2:])
            _set_run_font(r2, size_pt=size_pt, bold=bold, italic=italic, color=color)
            r2.font.superscript = True
        elif tok == "sigma^2":
            r1 = p.add_run("σ")
            _set_run_font(r1, size_pt=size_pt, bold=bold, italic=True, color=color)
            r2 = p.add_run("2")
            _set_run_font(r2, size_pt=size_pt, bold=bold, italic=italic, color=color)
            r2.font.superscript = True
        elif tok == ")^2":
            r1 = p.add_run(")")
            _set_run_font(r1, size_pt=size_pt, bold=bold, italic=italic, color=color)
            r2 = p.add_run("2")
            _set_run_font(r2, size_pt=size_pt, bold=bold, italic=italic, color=color)
            r2.font.superscript = True
        pos = m.end()
    if pos < len(clean):
        r = p.add_run(clean[pos:])
        _set_run_font(r, size_pt=size_pt, bold=bold, italic=italic, color=color)


def _add_para(
    doc: Document,
    text: str,
    size_pt: float = 13.0,
    indent: bool = True,
    bold_lead: str = "",
) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(5)
    if indent:
        p.paragraph_format.first_line_indent = Cm(1.0)
    if bold_lead:
        _add_formatted_runs(p, bold_lead, size_pt=size_pt, bold=True)
    _add_formatted_runs(p, text, size_pt=size_pt)


def _add_bullet(doc: Document, lead: str, body: str, numbered: bool = False) -> None:
    p = doc.add_paragraph(style="List Number" if numbered else "List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    if lead:
        _add_formatted_runs(p, lead, size_pt=13.0, bold=True)
    _add_formatted_runs(p, body, size_pt=13.0)


def _omath_run(text: str, italic: bool = True) -> str:
    sty = "" if italic else '<m:rPr><m:sty m:val="p"/></m:rPr>'
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"<m:r>{sty}<m:t>{esc}</m:t></m:r>"


def _omath_acc(base: str, acc_char: str = "\u0302") -> str:
    return (
        f'<m:acc><m:accPr><m:chr m:val="{acc_char}"/></m:accPr>'
        f'<m:e>{_omath_run(base, True)}</m:e></m:acc>'
    )


def _omath_sub(base: str, sub: str, base_italic: bool = True, sub_italic: bool = False) -> str:
    return f"<m:sSub><m:e>{_omath_run(base, base_italic)}</m:e><m:sub>{_omath_run(sub, sub_italic)}</m:sub></m:sSub>"


def _omath_sub_xml(base_xml: str, sub: str, sub_italic: bool = True) -> str:
    return f"<m:sSub><m:e>{base_xml}</m:e><m:sub>{_omath_run(sub, sub_italic)}</m:sub></m:sSub>"


def _omath_sup(base_xml: str, sup: str, sup_italic: bool = True) -> str:
    return f"<m:sSup><m:e>{base_xml}</m:e><m:sup>{_omath_run(sup, sup_italic)}</m:sup></m:sSup>"


def _omath_subsup_xml(base_xml: str, sub: str, sup: str) -> str:
    return (
        f"<m:sSubSup><m:e>{base_xml}</m:e>"
        f"<m:sub>{_omath_run(sub, True)}</m:sub>"
        f"<m:sup>{_omath_run(sup, True)}</m:sup></m:sSubSup>"
    )


def _omath_paren(inner_xml: str) -> str:
    return (
        '<m:d><m:dPr><m:begChr m:val="("/><m:endChr m:val=")"/></m:dPr>'
        f"<m:e>{inner_xml}</m:e></m:d>"
    )


def _omath_nary_sum(sub: str, expr_xml: str) -> str:
    return (
        "<m:nary><m:naryPr><m:chr m:val=\"∑\"/>"
        "<m:limLoc m:val=\"subSup\"/><m:supHide m:val=\"1\"/></m:naryPr>"
        f"<m:sub>{_omath_run(sub, True)}</m:sub><m:sup/><m:e>{expr_xml}</m:e></m:nary>"
    )


def _omath_for_eq(eq_num: str, fallback: str) -> str:
    sum_cost = _omath_paren(
        _omath_nary_sum(
            "k",
            _omath_sub("W", "k", True, True)
            + _omath_run(" · ", False)
            + _omath_sub("r", "jk", True, True),
        )
    )
    w_star_j = (
        _omath_sup(_omath_run("w", True), "*", sup_italic=False)
        + _omath_run("(", False)
        + _omath_run("j", True)
        + _omath_run(")", False)
    )
    if eq_num == "1.1":
        inner = (
            _omath_sub("c", "j", True, True)
            + _omath_run(" = ", False)
            + _omath_nary_sum(
                "k",
                _omath_sub("W", "k", True, True)
                + _omath_run(" · ", False)
                + _omath_sub("r", "jk", True, True),
            )
        )
    elif eq_num == "1.2":
        inner = (
            _omath_sub("JCT", "j", False, True)
            + _omath_run(" = ", False)
            + _omath_sub("t", "finish", True, False)
            + _omath_run("(", False) + _omath_run("j", True) + _omath_run(") − ", False)
            + _omath_sub("t", "sub", True, False)
            + _omath_run("(", False) + _omath_run("j", True) + _omath_run(")", False)
        )
    elif eq_num == "1.3":
        inner = w_star_j + _omath_run(" = ", False) + _omath_run("β", True) + _omath_run(" · ", False) + sum_cost
    elif eq_num == "1.4":
        inner = (
            w_star_j
            + _omath_run(" = ", False) + _omath_run("α", True) + _omath_run(" · ", False)
            + sum_cost
            + _omath_run(" · ", False)
            + _omath_sub_xml(_omath_acc("t"), "j", True)
        )
    elif eq_num in ("1.5", "3.2"):
        suffix = _omath_run(" (giờ)", False) if eq_num == "1.5" else ""
        inner = (
            _omath_sub("w", "2", True, False)
            + _omath_run("(", False) + _omath_run("j", True) + _omath_run(") = 3,0 · ", False)
            + _omath_run("max", False)
            + _omath_run("(0; ", False) + _omath_run("β", True) + _omath_run(" · ", False)
            + _omath_sub("GPUs", "j", False, True)
            + _omath_run(" − 0,25)", False)
            + suffix
        )
    elif eq_num == "3.1":
        inner = (
            w_star_j
            + _omath_run(" = ", False) + _omath_run("α", True) + _omath_run(" · ", False)
            + sum_cost
            + _omath_run(" · ", False)
            + _omath_subsup_xml(_omath_acc("t"), "j", "γ")
        )
    else:
        inner = _omath_run(fallback, True)
    return f'<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:oMath>{inner}</m:oMath></m:oMathPara>'


def _add_equation(doc: Document, formula: str, eq_num: str) -> None:
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_borderless(tbl)
    c0, c1 = tbl.rows[0].cells
    c0.width = Cm(14.0)
    c1.width = Cm(2.0)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(3)
    p0.paragraph_format.space_after = Pt(3)
    p0._p.append(parse_xml(_omath_for_eq(eq_num, formula)))
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(3)
    p1.paragraph_format.space_after = Pt(3)
    r1 = p1.add_run(f"({eq_num})")
    _set_run_font(r1, size_pt=12.0)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(2)


def _add_uet_table(
    doc: Document,
    headers: List[str],
    rows: List[List[str]],
    caption: str = "",
    font_pt: float = 10.0,
    borderless: bool = False,
    col_widths_cm: Optional[List[float]] = None,
) -> None:
    if caption:
        cp = doc.add_paragraph(style="UET Table Caption")
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(6)
        cp.paragraph_format.space_after = Pt(4)
        cp.paragraph_format.keep_with_next = True
        _add_formatted_runs(cp, caption, size_pt=12.0, italic=True)

    nrows = len(rows) + (1 if headers else 0)
    ncols = len(headers) if headers else len(rows[0])
    table = doc.add_table(rows=nrows, cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    if col_widths_cm and len(col_widths_cm) == ncols:
        table.autofit = False
        for col_idx, w_cm in enumerate(col_widths_cm):
            table.columns[col_idx].width = Cm(w_cm)
    if borderless:
        _set_borderless(table)
    else:
        _set_full_grid_borders(table)

    row_offset = 0
    if headers:
        hdr_row = table.rows[0]
        hdr_trPr = hdr_row._tr.get_or_add_trPr()
        hdr_trPr.append(OxmlElement("w:tblHeader"))
        hdr_trPr.append(OxmlElement("w:cantSplit"))
        hdr_cells = hdr_row.cells
        for j, h in enumerate(headers):
            if col_widths_cm and len(col_widths_cm) == ncols:
                hdr_cells[j].width = Cm(col_widths_cm[j])
            _set_cell_margins(hdr_cells[j], top=50, bottom=50, left=70, right=70)
            p = hdr_cells[j].paragraphs[0]
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            _add_formatted_runs(p, h, size_pt=font_pt, bold=True)
        row_offset = 1

    for i, r in enumerate(rows):
        row_obj = table.rows[i + row_offset]
        row_obj._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        row_cells = row_obj.cells
        is_group = len(r) > 1 and all(c == "" for c in r[1:])
        for j, val in enumerate(r):
            if col_widths_cm and len(col_widths_cm) == ncols:
                row_cells[j].width = Cm(col_widths_cm[j])
            _set_cell_margins(row_cells[j], top=45, bottom=45, left=70, right=70)
            p = row_cells[j].paragraphs[0]
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            _add_formatted_runs(p, val, size_pt=font_pt, italic=is_group)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def _add_figure(doc: Document, filename: str, caption: str, width_in: float = 5.95, max_height_in: float = 4.9) -> None:
    img_path = ASSETS_DIR / filename
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    height_in = width_in * (h_px / w_px)
    if height_in > max_height_in:
        scale = max_height_in / height_in
        width_in *= scale
        height_in = max_height_in
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(img_path), width=Inches(width_in), height=Inches(height_in))

    cap = doc.add_paragraph(style="UET Figure Caption")
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(0)
    cap.paragraph_format.space_after = Pt(6)
    _add_formatted_runs(cap, caption, size_pt=12.0, italic=True)


def _add_figure_pair(doc: Document, left_file: str, right_file: str, caption: str, each_width_in: float = 2.95) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    for idx, fname in enumerate((left_file, right_file)):
        img_path = ASSETS_DIR / fname
        with Image.open(img_path) as im:
            w_px, h_px = im.size
        height_in = each_width_in * (h_px / w_px)
        p.add_run().add_picture(str(img_path), width=Inches(each_width_in), height=Inches(height_in))
        if idx == 0:
            p.add_run("   ")
    cap = doc.add_paragraph(style="UET Figure Caption")
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(0)
    cap.paragraph_format.space_after = Pt(6)
    _add_formatted_runs(cap, caption, size_pt=12.0, italic=True)


def _setup_a4_section(sec, num_fmt: Optional[str] = None, start_at: Optional[int] = 1) -> None:
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(2.0)
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.0)
    sec.different_first_page_header_footer = False
    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False
    ftr = sec.footer
    for fp in list(ftr.paragraphs[1:]):
        fp._element.getparent().remove(fp._element)
    fp0 = ftr.paragraphs[0]
    fp0.text = ""
    fp0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if num_fmt is not None:
        _add_field(fp0, "PAGE", size_pt=11.0)
        sectPr = sec._sectPr
        for old in sectPr.findall(qn("w:pgNumType")):
            sectPr.remove(old)
        attrs = f'w:fmt="{num_fmt}"'
        if start_at is not None:
            attrs += f' w:start="{start_at}"'
        sectPr.append(parse_xml(f"<w:pgNumType {nsdecls('w')} {attrs}/>"))


def _start_new_section(doc: Document, num_fmt: str, start_at: int = 1) -> None:
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    _setup_a4_section(sec, num_fmt=num_fmt, start_at=start_at)


def _add_preamble_heading(doc: Document, title: str, centered: bool = True, size_pt: float = 13.0, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if centered else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(18)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    _set_run_font(r, size_pt=size_pt, bold=True)


def _add_chapter(doc: Document, title: str, numbered: bool = True, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    h = doc.add_heading("", level=1)
    h.paragraph_format.space_before = Pt(0)
    h.paragraph_format.space_after = Pt(8)
    h.paragraph_format.keep_with_next = True
    r = h.add_run(title)
    _set_run_font(r, size_pt=16.0, bold=True)


def main() -> None:
    from docx.enum.style import WD_STYLE_TYPE

    doc = Document()
    doc.settings.element.append(parse_xml(f'<w:updateFields {nsdecls("w")} w:val="true"/>'))
    for st_name, sz in [
        ("Normal", 13.0),
        ("Heading 1", 16.0),
        ("Heading 2", 14.0),
        ("Heading 3", 13.0),
        ("List Bullet", 13.0),
        ("List Number", 13.0),
    ]:
        if st_name in doc.styles:
            _set_style_font(doc.styles[st_name], FONT_MAIN, sz)

    for cap_style in ("UET Figure Caption", "UET Table Caption"):
        if cap_style not in doc.styles:
            st = doc.styles.add_style(cap_style, WD_STYLE_TYPE.PARAGRAPH)
            _set_style_font(st, FONT_MAIN, 12.0)
            st.font.italic = True

    # Section 0: Bia va phu bia (khong danh so trang)
    _setup_a4_section(doc.sections[0], num_fmt=None, start_at=None)

    logo_png = _export_uet_logo()
    try:
        _add_cover(doc, logo_png, is_subcover=False)
        _add_cover(doc, logo_png, is_subcover=True)
    finally:
        if logo_png is not None and logo_png.exists():
            logo_png.unlink()

    # Section 1: Phan dau danh so La Ma thuong (i, ii, iii...)
    _start_new_section(doc, num_fmt="lowerRoman", start_at=1)

    # LOI CAM ON
    _add_preamble_heading(doc, "LỜI CẢM ƠN", centered=True, size_pt=13.0, page_break=False)
    _add_para(
        doc,
        "Đầu tiên, nhóm thực hiện xin bày tỏ lòng biết ơn chân thành và sâu sắc tới TS. Dương Lê Minh (Bộ môn Mạng và Truyền thông máy tính, Trường Đại học Công nghệ – Đại học Quốc gia Hà Nội), giảng viên phụ trách học phần Các chuyên đề trong Mạng máy tính và Truyền thông dữ liệu, người đã tận tình định hướng phương pháp tiếp cận theo dự án, rèn luyện tư duy tái lập thực nghiệm chặt chẽ và góp ý thẳng thắn trong suốt quá trình thực hiện báo cáo.",
    )
    _add_para(
        doc,
        "Nhóm xin gửi lời cảm ơn tới quý thầy, cô trong Khoa Công nghệ Thông tin nói riêng và Trường Đại học Công nghệ – Đại học Quốc gia Hà Nội nói chung đã truyền đạt những kiến thức nền tảng quý báu về hệ thống phân tán, mạng máy tính và khoa học dữ liệu.",
    )
    _add_para(
        doc,
        "Cuối cùng, nhóm trân trọng cảm ơn nhóm tác giả công trình Starburst (hội nghị USENIX ATC 2024) cùng các nhóm nghiên cứu công bố dữ liệu cụm GPU mở từ hệ thống Helios Venus và Microsoft Philly vì đã chia sẻ mã nguồn mô phỏng skyburst và tập nhật ký vận hành thực tế phục vụ nghiên cứu đối chứng.",
    )

    # TOM TAT (12pt theo mau trinh bay UET)
    _add_preamble_heading(doc, "TÓM TẮT", centered=True, size_pt=13.0)
    _add_para(
        doc,
        "Trong các trung tâm tính toán trí tuệ nhân tạo, nhu cầu sử dụng bộ xử lý đồ họa (GPU) biến động mạnh theo từng đợt thử nghiệm. Kiến trúc đám mây lai tận dụng cụm nội bộ cố định và thuê thêm đám mây lúc cao điểm, nhưng đòi hỏi bộ lập lịch cân bằng giữa giảm chi phí thuê ngoài và giữ thời gian hoàn thành công việc (JCT) trung bình tăng trong giới hạn cho phép. Báo cáo tái lập trọn vẹn các thí nghiệm mô phỏng của bộ lập lịch Starburst (USENIX ATC 2024) trên bộ mô phỏng nguyên bản skyburst, đồng thời kiểm chứng và khắc phục hai giả định thực tiễn còn bỏ ngỏ: tác động của dự báo thời lượng chạy ngay lúc nộp đơn và chi phí thu hồi công việc từ đám mây.",
        size_pt=12.0,
    )
    _add_para(
        doc,
        "Báo cáo triển khai qua ba giai đoạn có đối chứng. Trước hết, nhóm tái lập đủ mười nhóm đồ thị chính (Hình 7 đến Hình 16) và kiểm chứng bằng phép chồng nét vector lên PDF công bố. Tiếp theo, trên hai nhật ký lớn Helios Venus (65.912 công việc hoàn thành) và Microsoft Philly (83.140 công việc), nhóm xây dựng khung trích xuất đặc trưng nhân quả theo mốc hoàn tất để chống rò rỉ tương lai, giải mã nguyên nhân sụt giảm của hồi quy thông thường và đề xuất hồi quy Tweedie kèm hiệu chỉnh lũy thừa và mô hình hai tầng Two-Stage Hurdle. Cuối cùng, nhóm đánh giá cơ chế lai có cổng lọc chi phí cùng mười mô-đun mở rộng (A–J): mô phỏng đo thử một epoch chọn lọc kèm đo phần cứng NVMe/CPU, bộ điều khiển Guardrail PI triệt tiêu vượt trần quá tải, năm phép kiểm toán dữ liệu thô, gói máy ảo rời rạc, thị trường Spot/hạn mức/egress, dị thể WAN, công bằng Jain/SLA, lỗi hạ tầng nút/Spot và cơ chế chuyển việc về khi cụm nội bộ có GPU trống (Pull-on-Free Migration).",
        size_pt=12.0,
    )
    _add_para(
        doc,
        "Kết quả cho thấy 10/14 chuỗi đường cong đạt sai số hình học chuẩn hóa không quá 9,10 × 10^-9. Trên Helios 64 nút (s = 0,911) tại +5% JCT, hồi quy bình phương logarit thua cả quy tắc chỉ nhìn số GPU (40,52% so với 48,69%) do nén thời lượng dự báo trung bình của nhóm 10% dài nhất từ 1.549,8 phút còn 134,5 phút; CatBoost-Tweedie phục hồi vùng đuôi lên 521,4 phút (tỷ lệ chi phí trọng số 1,107) đạt 58,53% (62,24% khi hiệu chỉnh lũy thừa, 61,60% ở Hurdle-Power 1.35, 0 lần đưa việc về) và dẫn đầu nhóm dự báo thực tế trên Philly 36 nút (12,76% ở +2% và 20,17% ở +5% JCT). Khi 33,90% tác vụ đa GPU không tạm dừng được (băng thông 10–40 Gbps) hoặc khi có giá Spot biến động kèm nhà cung cấp thu hồi máy Spot với xác suất 5% mỗi giờ và phí truyền ra, Star-Wait giảm còn 4,68%–4,69% và 31,28% ở +2% JCT, còn cơ chế lai và CatBoost-Tweedie giữ 44,80% và 46,69%. Với cơ chế Pull-on-Free + Tweedie (Mô-đun J, 100% nhân quả, lưu–phục hồi trạng thái), biên nội suy vượt Star-Wait tại các mốc đối chứng +2% và +5% JCT trên cả Helios (57,86% / 70,55% lý tưởng; 52,35% / 65,42% gói VM + khởi động + phụ phí; 41,32% / 60,76% khi 33,9% đa GPU không tạm dừng) lẫn Philly (26,37% / 28,21% lý tưởng; 24,34% / 27,79% gói VM). Ngoài ra, Hetero-Aware Tweedie đạt 70,39% ở cấu hình đã khóa +2% (WAN 10 Gbps), SLA-Fair Tweedie đưa vi phạm SLA về 0,00% và Guardrail PI đạt 0/22 cấu hình vượt trần JCT trung bình kể cả tại s = 1,741.",
        size_pt=12.0,
    )
    _add_para(
        doc,
        "lập lịch đám mây lai, Starburst, dự báo thời lượng bảo toàn đuôi, hồi quy Tweedie, thu hồi công việc.",
        size_pt=12.0,
        indent=False,
        bold_lead="Từ khóa: ",
    )

    # LOI CAM DOAN
    _add_preamble_heading(doc, "LỜI CAM ĐOAN", centered=True, size_pt=13.0)
    _add_para(
        doc,
        "Nhóm thực hiện xin cam đoan nội dung trình bày trong báo cáo môn học này là kết quả nghiên cứu, cài đặt và chạy thực nghiệm nghiêm túc của chính nhóm, không sao chép trái phép tài liệu hoặc công trình của người khác ngoài các nguồn đã trích dẫn đầy đủ trong mục Tài liệu tham khảo.",
    )
    _add_para(doc, "Cụ thể, nhóm cam kết ba nguyên tắc trung thực học thuật sau:")
    _add_bullet(doc, "", "Mã nguồn bộ mô phỏng gốc skyburst do nhóm tác giả Starburst công bố được giữ nguyên trạng 100%, không chỉnh sửa bất kỳ dòng logic lập lịch cốt lõi nào.", numbered=True)
    _add_bullet(doc, "", "Mọi đặc trưng đầu vào của mô hình dự báo đều tuân thủ tính nhân quả tại thời điểm nộp công việc qua hàng đợi ưu tiên theo mốc kết thúc; kiểm toán bổ sung C2 cũng đã kiểm chứng riêng tác động khi loại bỏ hoàn toàn 59 công việc kiểm định Helios và 234 công việc kiểm định Philly kết thúc sau mốc bắt đầu tập kiểm tra.", numbered=True)
    _add_bullet(doc, "", "Các con số tái tính độc lập (348/348 ô trên năm bảng chính của Khoảng trống 1–2, 1.428/1.428 giá trị tổng hợp trên 4.273 dòng của chín lượt quét đầu ở sai số dưới 10^-9, và kiểm toán Codex cho mã nguồn/số liệu E–J) cùng 23/23 kiểm thử đơn vị đều khớp phạm vi đối chiếu đã công bố; mọi hạn chế và trường hợp giới hạn đều được báo cáo công khai, minh bạch.", numbered=True)

    sig_p = doc.add_paragraph()
    sig_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    sig_p.paragraph_format.space_before = Pt(28)
    r_sig = sig_p.add_run("Hà Nội, ngày ..... tháng ..... năm 2026\nĐại diện nhóm sinh viên\n(Ký và ghi rõ họ tên)\n\n\n[Họ và tên sinh viên / Nhóm thực hiện]")
    _set_run_font(r_sig, size_pt=12.5, italic=True)

    # MUC LUC, DANH SACH HINH VE, DANH SACH BANG
    _add_preamble_heading(doc, "Mục lục", centered=False, size_pt=13.0)
    p_toc = doc.add_paragraph()
    _add_field(p_toc, 'TOC \\o "1-3" \\h \\z \\u', size_pt=12.0)

    _add_preamble_heading(doc, "Danh sách hình vẽ", centered=False, size_pt=13.0)
    p_lof = doc.add_paragraph()
    _add_field(p_lof, 'TOC \\h \\z \\t "UET Figure Caption,1"', size_pt=12.0)

    _add_preamble_heading(doc, "Danh sách bảng", centered=False, size_pt=13.0)
    p_lot = doc.add_paragraph()
    _add_field(p_lot, 'TOC \\h \\z \\t "UET Table Caption,1"', size_pt=12.0)
    p_note = doc.add_paragraph()
    _set_run_font(p_note.add_run("(Trong Microsoft Word: nhấn Ctrl+A rồi F9 để cập nhật đầy đủ số trang cho Mục lục và các Danh sách.)"), size_pt=10.5, italic=True)

    # BANG KY HIEU VA CHU VIET TAT
    _add_preamble_heading(doc, "Bảng ký hiệu và chữ viết tắt", centered=False, size_pt=13.0)
    _add_uet_table(
        doc,
        ["Chữ viết tắt", "Tên đầy đủ và ý nghĩa trong báo cáo"],
        [
            ["AI / ML", "Artificial Intelligence / Machine Learning (Trí tuệ nhân tạo / Học máy)"],
            ["ATC", "USENIX Annual Technical Conference (Hội nghị kỹ thuật thường niên USENIX)"],
            ["CPU / GPU", "Central Processing Unit / Graphics Processing Unit (Bộ xử lý trung tâm / đồ họa)"],
            ["CV", "Coefficient of Variation (Hệ số biến thiên đo mức dồn dập khi công việc đến)"],
            ["EDF / FCFS / SJF", "Earliest Deadline First / First-Come First-Served / Shortest Job First (Các quy tắc xếp hàng)"],
            ["HoL", "Head-of-Line blocking (Hiện tượng tắc đầu hàng trong hàng đợi tuần tự)"],
            ["JCT", "Job Completion Time (Thời gian hoàn thành công việc từ lúc nộp tới lúc xong)"],
            ["LLM", "Large Language Model (Mô hình ngôn ngữ lớn)"],
            ["MAE / MedAE", "Mean Absolute Error / Median Absolute Error (Sai số tuyệt đối trung bình / trung vị)"],
            ["No-TE", "No Time Estimator (Phương pháp không dùng bộ dự báo thời lượng chạy)"],
            ["OO", "Out-of-Order scheduling (Lập lịch vượt hàng nhằm lấp khe tài nguyên trống)"],
            ["PI", "Proportional–Integral controller (Bộ điều khiển phản hồi Tỷ lệ – Tích phân)"],
            ["PPO / RL", "Proximal Policy Optimization / Reinforcement Learning (Học tăng cường)"],
            ["ROC-AUC", "Area Under the Receiver Operating Characteristic Curve (Chất lượng phân loại nhị phân)"],
            ["VM", "Virtual Machine (Máy ảo thuê trên đám mây công cộng)"],
        ],
        font_pt=11.0,
        col_widths_cm=[3.2, 12.8],
    )
    _add_para(doc, "Ký hiệu toán học", indent=False, bold_lead="")
    _add_uet_table(
        doc,
        [],
        [
            ["c_j", "Đơn giá trọng số theo đơn vị thời gian của công việc j"],
            ["C_hat_j", "Chi phí đám mây ước tính của công việc j tại thời điểm nộp (r_j · t_hat_j)"],
            ["P", "Tỷ lệ ngân sách thời gian chờ mục tiêu trong công thức phân bổ gốc của Starburst"],
            ["p_dur", "Thời lượng mô phỏng đo thử (giờ hoặc phút, không vượt thời lượng thật t_j)"],
            ["p_nonpreempt", "Tỷ lệ công việc không hỗ trợ tạm dừng và lưu trạng thái"],
            ["r_j, r_jk", "Tổng đơn giá tài nguyên công việc j (r_j = ∑ W_k · r_jk) và nhu cầu tài nguyên loại k"],
            ["r_init", "Hệ số rút gọn hạn chờ vòng đầu trong cơ chế lai chọn lọc"],
            ["s", "Hệ số tải tương đối giữa tổng nhu cầu luồng việc và sức chứa cụm nội bộ"],
            ["t_j, t_hat_j", "Thời lượng chạy thực tế và thời lượng dự báo của công việc j (tính bằng giờ trong công thức; đổi sang phút khi trình bày bảng chi tiết)"],
            ["t_sub(j), t_finish(j)", "Thời điểm người dùng nộp và thời điểm hoàn thành thực tế công việc j"],
            ["T_max", "Ngưỡng thăm dò tối đa trên đám mây của Star-Wait (15 phút = 0,25 giờ)"],
            ["w*(j), w_1(j), w_2(j)", "Hạn chờ tổng quát, hạn chờ vòng đầu cơ chế lai và hạn chờ vòng hai sau thu hồi (giờ)"],
            ["W_k", "Trọng số đơn giá cho loại tài nguyên k (W_GPU = 1, W_CPU = 1/53)"],
            ["α, α_t, β", "Hệ số tỷ lệ chờ tĩnh, hệ số cập nhật trực tuyến của bộ điều khiển PI và hệ số chờ tài nguyên"],
            ["γ", "Số mũ hiệu chỉnh lũy thừa cho thời lượng dự báo (với t_hat_j tính bằng giờ)"],
            ["Δ_ovh(j)", "Độ trễ phụ trội thu hồi công việc j (phút); chi phí phụ trội quy đổi theo c_j · Δ_ovh(j)/60"],
            ["ρ, ρ_cost", "Hệ số tương quan xếp hạng Spearman theo thời lượng và theo chi phí công việc"],
            ["τ_q", "Ngưỡng phân vị chi phí tốp q% được cố định từ tập kiểm định"],
        ],
        font_pt=11.0,
        borderless=True,
        col_widths_cm=[3.5, 12.5],
    )

    # Section 2: Noi dung chinh danh so A Rap bat dau tu 1
    _start_new_section(doc, num_fmt="decimal", start_at=1)

    # MO DAU
    _add_chapter(doc, "Mở đầu", numbered=False, page_break=False)
    for para_txt in [
        "Trong các phòng thí nghiệm đại học và trung tâm nghiên cứu trí tuệ nhân tạo hiện nay, nhu cầu sử dụng bộ xử lý đồ họa (GPU) để huấn luyện mô hình học sâu biến động rất thất thường theo chu kỳ nộp bài, thời hạn công bố hoặc các đợt thử nghiệm ý tưởng mới. Nếu tổ chức đầu tư cụm máy chủ nội bộ đủ lớn để gánh trọn mọi đỉnh tải, phần lớn GPU sẽ nằm nhàn rỗi vào những ngày bình thường và gây lãng phí ngân sách đầu tư ban đầu. Ngược lại, nếu thuê hoàn toàn trên đám mây công cộng (public cloud), hóa đơn vận hành sẽ tăng rất nhanh do những tác vụ huấn luyện lớn thường kéo dài hàng chục đến hàng trăm giờ liên tục. Mô hình điện toán đám mây lai (hybrid cloud), hay còn gọi là cơ chế tràn tải lên đám mây (cloud bursting), dung hòa hai thái cực trên bằng cách xử lý phần việc nền tảng tại cụm nội bộ sẵn có và chỉ thuê thêm máy trên đám mây công cộng khi hàng đợi bị dồn ứ. Thách thức cốt lõi của kiến trúc này nằm ở bộ lập lịch: phải quyết định công việc nào cần giữ lại chờ cụm nội bộ trống chỗ và công việc nào nên đẩy sớm ra đám mây để hóa đơn thuê ngoài giảm mạnh nhất mà thời gian hoàn thành công việc (JCT) trung bình của người dùng không bị kéo dài quá ngưỡng chấp nhận.",
        "Công trình Starburst: A Cost-aware Scheduler for Hybrid Cloud công bố tại hội nghị USENIX ATC 2024 đã đề xuất một giải pháp thanh lịch cho bài toán trên thông qua quy tắc chờ tỷ lệ chi phí (Compute-Wait) và cơ chế tự phát hiện công việc dài (Star-Wait) kết hợp đưa công việc về hàng đợi nội bộ sau 15 phút thăm dò. Dù đạt kết quả rất ấn tượng trên thử nghiệm của nhóm tác giả, khi đưa thuật toán từ bài báo vào vận hành trong một cụm GPU thực tế, báo cáo nhận thấy còn hai giả định quan trọng chưa được kiểm chứng đầy đủ. Thứ nhất, các mô phỏng quy mô lớn trong bài báo hoặc dùng thẳng thời lượng thật của công việc (vốn chưa thể biết trước ở giây phút nộp đơn), hoặc chỉ kiểm tra bằng nhiễu Gaussian đối xứng có kỳ vọng trước cắt biên không lệch khỏi thời lượng thật, trong khi mọi mô hình học máy thực tế trên dữ liệu lệch phải cực đoan đều có xu hướng kéo dự báo của các công việc khổng lồ xuống rất thấp. Thứ hai, cơ chế thu hồi từ đám mây của bài báo mặc định rằng 100% công việc chạy quá 15 phút đều có thể tạm dừng ngang, lưu trạng thái và khởi động lại ngay tại cụm nhà với phụ trội thời gian và chi phí bằng không — một giả định thường bị phá vỡ khi hệ thống chạy các tác vụ đóng gói sẵn hoặc nhiều GPU liên nút.",
        "Xuất phát từ vấn đề trên, mục tiêu của báo cáo môn học là tái lập trọn vẹn bộ thí nghiệm công bố của Starburst nhằm kiểm chứng nền tảng đánh giá, sau đó mở rộng điều tra định lượng để giải mã và khắc phục hai giả định thực tiễn vừa nêu trên hai bộ nhật ký cụm GPU quy mô lớn là Helios Venus và Microsoft Philly. Đối tượng nghiên cứu của báo cáo là họ chính sách chờ có giới hạn thời gian trong lập lịch đám mây lai (gồm đẩy ngay, chờ hằng số, chờ theo tài nguyên, chờ theo chi phí và thu hồi vòng hai) cùng các cơ chế cải tiến được đề xuất gồm hồi quy bảo toàn đuôi, hiệu chỉnh lũy thừa, cổng lọc chi phí chọn lọc, mô phỏng đo thử một epoch chọn lọc và điều khiển trực tuyến. Phạm vi nghiên cứu bao phủ các tập dữ liệu sạch lẫn tập dữ liệu thô chứa đầy đủ công việc bị lỗi hoặc bị hủy, dưới các kịch bản mô phỏng rời rạc có kiểm chứng đối xứng.",
        "Để các kết quả đáng tin cậy và có thể kiểm tra lại từng bước, báo cáo sử dụng phương pháp thực nghiệm có đối chứng trên ba nguyên tắc chặt chẽ. Thứ nhất, mọi phép tái lập bài báo gốc chạy trên nguyên bản bộ mô phỏng skyburst không thay đổi bất kỳ dòng logic lập lịch cốt lõi nào, và được đối chiếu tự động bằng cách trích xuất trực tiếp tọa độ đường cong vector nhúng trong tệp PDF công bố để đo khoảng cách hình học chuẩn hóa. Thứ hai, toàn bộ quy trình huấn luyện bộ dự báo và trích xuất đặc trưng tuân thủ tính nhân quả tại thời điểm nộp đơn bằng hàng đợi ưu tiên theo mốc hoàn tất, tách bạch ba tập dữ liệu theo trục thời gian (huấn luyện, kiểm định, kiểm tra) kèm kiểm toán bổ sung C2 lọc chặt các đơn vắt qua mốc cắt. Thứ ba, mọi đánh giá mở rộng đều tách rõ ba thước đo riêng biệt: biên nội suy trên tập kiểm tra, điểm lưới thực đo tốt nhất dưới trần ngân sách, và cấu hình đã khóa từ tập kiểm định kèm JCT thực đo; các bảng tổng hợp chính và mười mô-đun mở rộng (A–J) đã qua kiểm toán độc lập (tái tính tự động kết hợp Codex CLI) và bộ 23 kiểm thử đơn vị tự động.",
        "Về mặt khoa học, báo cáo chứng minh rằng ngay cả khi giữ nguyên thứ hạng thời lượng hoàn hảo vẫn chưa đủ để bảo toàn hiệu quả lập lịch và hiện tượng co biên độ vùng đuôi là nguyên nhân trực tiếp khiến các mô hình tối ưu sai số logarit thất bại, qua đó giải thích nghịch lý của phép kiểm tra nhiễu đối xứng ở Phụ lục A.6 bài báo gốc. Về mặt thực tiễn, báo cáo cung cấp sổ tay lựa chọn chính sách rõ ràng theo từng điều kiện hạ tầng: khi nào nên dùng cơ chế thu hồi truyền thống, khi nào nên dùng dự báo bảo toàn đuôi không thu hồi, khi nào nên kết hợp cổng lọc lai để chống mất ổn định trước các công việc không tạm dừng được, và khi nào việc đo thử chọn lọc nhóm 10% công việc nặng nhất mang lại hiệu quả ròng cao nhất trong mô phỏng.",
        "Nội dung còn lại của báo cáo được trình bày trong bốn chương, theo sau bởi phần Kết luận, Phụ lục và Tài liệu tham khảo:",
    ]:
        _add_para(doc, para_txt)

    for lead, desc in [
        ("Chương 1. Cơ sở lý thuyết và bài toán lập lịch đám mây lai. ", "Chương này trình bày bối cảnh tràn tải lên đám mây công cộng bằng các ví dụ trực quan cho người mới tiếp cận, hệ thống phương trình các chính sách chờ của Starburst và phân tích chi tiết hai khoảng trống thực tiễn cần giải quyết."),
        ("Chương 2. Tái lập và kiểm chứng thực nghiệm bài báo Starburst. ", "Chương này mô tả dữ liệu, quy trình tái lập năm bước tự động và kết quả đối chiếu tọa độ vector trực tiếp trên mười nhóm thí nghiệm từ Hình 7 đến Hình 16 của bài báo gốc, nêu rõ cả phần trùng khớp lẫn các sai khác nhỏ còn tồn tại."),
        ("Chương 3. Phân tích dữ liệu, phương pháp đề xuất và thiết kế kiểm chứng. ", "Chương này phân tích đặc trưng phân phối đuôi dài trên dữ liệu cụm GPU thật, đúc kết bài học từ năm hướng thử nghiệm AI trước đó, thiết kế khung trích xuất đặc trưng nhân quả chống rò rỉ tương lai, trình bày các cơ chế đề xuất (hồi quy Tweedie, Two-Stage Hurdle, hiệu chỉnh lũy thừa, quy tắc chọn việc đáng giữ chờ, Guardrail PI, nhận thức giá Spot, dị thể WAN và Pull-on-Free Migration) cùng thiết kế mười mô-đun kiểm chứng A–J."),
        ("Chương 4. Kết quả và thảo luận. ", "Chương này lần lượt trình bày kết quả chứng minh hiệu ứng co đuôi, biên Pareto trên Helios Venus, kiểm chứng chéo trên Microsoft Philly, độ bền dưới chi phí thu hồi thực tế, kết quả mười mô-đun mở rộng A–J và bảng tổng hợp ranh giới kết luận cho từng phép kiểm tra."),
        ("Kết luận. ", "Phần này tổng kết những đóng góp chính so với mục tiêu đặt ra, chỉ rõ các giới hạn của dữ liệu và phương pháp hiện tại, đồng thời nêu hướng nghiên cứu và triển khai tiếp theo."),
    ]:
        _add_para(doc, desc, bold_lead=lead)

    # CHUONG 1
    _add_chapter(doc, "Chương 1. Cơ sở lý thuyết và bài toán lập lịch đám mây lai")
    _add_section(doc, "1.1. Mô hình hệ thống đám mây lai và hai mục tiêu đánh đổi")
    _add_para(
        doc,
        "Trong kiến trúc tính toán đám mây lai (hybrid cloud), một tổ chức sở hữu sẵn cụm máy chủ nội bộ (on-premise cluster) gồm M máy chủ vật lý, mỗi máy được trang bị cố định một số lượng GPU và CPU nhất định (chẳng hạn cụm 64 nút máy, mỗi nút gồm 8 GPU và 48 CPU, tương đương tổng cộng 512 GPU dùng riêng). Vì cụm máy chủ này đã được đầu tư từ trước và tiền điện vận hành gần như không đổi theo thời gian, chi phí sử dụng máy nội bộ được xem là chi phí chìm. Do đó, người quản trị luôn muốn giữ máy nội bộ chạy càng kín càng tốt.",
    )
    _add_para(
        doc,
        "Khi số lượng đơn đặt việc dồn về vượt quá sức chứa trống của cụm nội bộ, hệ thống có thể thuê thêm máy từ các nhà cung cấp đám mây công cộng (public cloud) theo cơ chế tràn tải (cloud bursting) hay điều phối liên đám mây [6]. Nguồn máy trên đám mây gần như vô hạn và cấp phát nhanh, nhưng hóa đơn được tính trực tiếp theo từng đơn vị tài nguyên và từng phút sử dụng thực tế. Mỗi công việc j được người dùng nộp vào hệ thống tại thời điểm t_sub(j) mang theo hai thông tin cơ bản: nhu cầu tài nguyên cứng r_jk (số GPU và CPU cần cấp đồng thời) và thời lượng chạy thực tế t_j (chỉ biết chắc chắn sau khi công việc kết thúc hoàn toàn).",
    )
    _add_para(
        doc,
        "Để đánh giá chất lượng của một bộ lập lịch đám mây lai, hệ thống theo dõi đồng thời hai thước đo trái chiều nhau. Thước đo thứ nhất là tổng chi phí thuê đám mây công cộng. Theo quy ước trong công trình Starburst [4], đơn giá trọng số theo đơn vị thời gian của công việc j được tính bằng tổng tuyến tính các tài nguyên yêu cầu:",
    )
    _add_equation(doc, "c_j = ∑_k W_k · r_jk", "1.1")
    _add_para(
        doc,
        "trong đó W_k là trọng số đơn giá của tài nguyên loại k; trên cụm Helios Venus, giá trị chuẩn là W_GPU = 1 và W_CPU = 1/53. Nếu một công việc chạy trên đám mây trong khoảng thời gian τ, hóa đơn của đoạn chạy đó tỷ lệ thuận với tích c_j · τ. Thước đo thứ hai là thời gian hoàn thành công việc (JCT) trung bình trên toàn bộ luồng công việc, tính từ lúc người dùng nộp đơn đến lúc công việc hoàn tất hoàn toàn:",
        indent=False,
    )
    _add_equation(doc, "JCT_j = t_finish(j) − t_sub(j)", "1.2")
    _add_para(
        doc,
        "Tùy theo kịch bản vận hành, giá trị JCT_j có thể phân rã thành tổng của thời gian chờ vòng đầu tại cụm nội bộ (w_1 hoặc tối đa w*(j)), thời lượng thực thi thực tế t_j, và nếu phát sinh sẽ cộng thêm chờ vòng hai w_2(j), phụ trội lưu trạng thái/khởi động lại Δ_ovh, trễ khởi động máy ảo đám mây hoặc thời lượng đo thử ban đầu p_dur.",
    )
    _add_para(
        doc,
        "Để bất kỳ bạn đọc nào chưa quen thuộc với hạ tầng cụm GPU cũng có thể hình dung chính xác bài toán, hãy liên tưởng hệ thống như một xưởng in quy mô lớn. Trong phép ví von này, mỗi GPU tương ứng với một máy in chuyên dụng; cụm máy nội bộ là dàn máy in đã mua sẵn đặt tại xưởng; còn đám mây công cộng giống như việc thuê tiệm in bên ngoài và trả tiền đúng theo tích số máy in nhân với số giờ thuê. Nếu hễ thiếu máy là đẩy đơn ra tiệm ngoài ngay lập tức, hóa đơn thuê ngoài sẽ rất cao. Ngược lại, nếu giữ tất cả khách đứng chờ đến khi máy xưởng rảnh mới cho in, thời gian giao hàng trung bình cho cả xưởng sẽ bị kéo giãn nặng nề.",
    )
    _add_para(
        doc,
        "Ví dụ trục thời gian sáu đơn hàng sau đây minh họa rõ sự khác biệt giữa thời gian chờ, JCT và hiện tượng tắc đầu hàng. Giả sử xưởng chỉ có 8 máy in và tại phút 0 đang chạy hai đơn nền: đơn A_1 chiếm 6 máy đến hết phút 10 và đơn A_2 chiếm 2 máy đến hết phút 6. Đến phút 1, đơn lớn B cần trọn 8 máy và chạy 60 phút được nộp vào nhưng phải tạm kẹt vì cụm đang bận. Kế tiếp vào các phút 2, 3 và 4, ba đơn nhỏ C, D, E lần lượt nộp vào, mỗi đơn chỉ cần 2 máy và chạy 4 phút. Nếu xưởng đẩy ngay đơn B ra tiệm ngoài theo chế độ không chờ (No-Wait), hóa đơn thuê ngoài lập tức phát sinh trọn 8 × 1 = 8 GPU-giờ. Ngược lại, nếu xưởng giữ đơn B lại và xếp hàng nghiêm ngặt theo thứ tự đến trước chạy trước (FIFO), thì ngay tại phút 6 khi đơn A_2 xong và giải phóng 2 máy rảnh — chưa đủ 8 máy cho đơn B nhưng vừa khít cho đơn C — các đơn nhỏ C, D, E vẫn bị chặn đứng sau lưng đơn B tới tận phút 10 (hiện tượng tắc đầu hàng, Head-of-Line blocking, HoL). Với lập lịch vượt hàng (Out-of-Order, OO), bộ điều phối đưa đơn C vào chạy ngay trên khe 2 máy rảnh trong khoảng phút 6–10 mà không làm chậm đơn B dù chỉ một giây, nhờ vậy giảm mạnh JCT trung bình của số đông đơn nhỏ (Hình 1.1).",
    )
    _add_figure(
        doc,
        "fig1_1_hol_timeline.png",
        "Hình 1.1: Trục thời gian minh họa hiện tượng tắc đầu hàng (HoL) trên cụm 8 GPU với sáu đơn hàng: (a) No-Wait đẩy ngay đơn B ra đám mây tốn 8 GPU-giờ; (b) hàng đợi FIFO bỏ phí khe 2 GPU trống trong phút 6–10 và chặn các đơn nhỏ; (c) lập lịch vượt hàng (OO) lấp khe trống bằng đơn C mà không làm chậm đơn B.",
    )
    _add_uet_table(
        doc,
        ["Khái niệm", "Giải thích trực quan trong lập lịch cụm GPU"],
        [
            ["Công việc (job)", "Một tác vụ huấn luyện hoặc suy luận AI mang thời điểm nộp, số GPU/CPU yêu cầu và thời lượng chạy thực tế t_j."],
            ["GPU-giờ", "Đơn vị đo khối lượng tài nguyên tiêu tốn, bằng tích số GPU sử dụng nhân với số giờ chạy."],
            ["Hệ số tải (s)", "Tỷ số giữa tổng nhu cầu GPU-giờ của luồng công việc với tổng công suất cụm nội bộ trong cùng khoảng thời gian (s < 1: vừa tải; s >= 1: quá tải)."],
            ["JCT trung bình", "Khoảng thời gian trung bình từ lúc nộp đơn đến khi xong; tăng +2% JCT nghĩa là trung bình người dùng đợi thêm 2%."],
            ["Biên Pareto chi phí – JCT", "Tập hợp các điểm đánh đổi tốt nhất giữa phần trăm giảm tiền thuê đám mây và phần trăm tăng JCT trung bình."],
            ["Thu hồi", "Tạm dừng một công việc đang chạy trên đám mây, lưu trạng thái dở dang (checkpoint) rồi chuyển về cụm nội bộ chạy tiếp khi có chỗ."],
            ["Phụ trội thu hồi", "Thời gian trễ và tiền thuê phát sinh thêm cho thao tác lưu trạng thái, trả máy đám mây và nạp lại khi thu hồi công việc."],
            ["Kịch bản biết trước thật", "Kịch bản đối chứng lý tưởng giả định hệ thống biết chính xác 100% thời lượng t_j ngay tại thời điểm người dùng nộp đơn."],
            ["Phân phối đuôi dài", "Đa số công việc kết thúc trong vài phút, nhưng nhóm 10% công việc dài nhất chiếm hơn 96% tổng GPU-giờ của hệ thống."],
            ["Hiệu ứng co đuôi", "Xu hướng mô hình hồi quy kéo dự đoán của các công việc cực lớn về gần mức trung bình chung, làm mất độ phân biệt chi phí."],
            ["Tập kiểm định và kiểm tra", "Tập kiểm định dùng để chỉnh tham số và chọn ngưỡng; tập kiểm tra tách biệt hoàn toàn và chỉ dùng để đánh giá một lần cuối."],
            ["Rò rỉ tương lai", "Sai sót khi vô tình đưa thông tin của các công việc chưa kết thúc tại thời điểm dự đoán vào đặc trưng đầu vào của mô hình."],
        ],
        caption="Bảng 1.1: Từ điển tra cứu nhanh mười hai khái niệm cốt lõi dùng trong báo cáo, giải thích theo ngữ cảnh lập lịch cụm GPU.",
        font_pt=10.5,
    )

    _add_section(doc, "1.2. Kiến trúc và các chính sách chờ của Starburst")
    _add_subsection(doc, "1.2.1. Họ chính sách chờ có giới hạn thời gian")
    _add_para(
        doc,
        "Khung lập lịch của Starburst [4] vận hành theo nguyên lý “chờ có hạn rồi mới tràn tải” (wait-then-cloud). Khi công việc j được nộp vào hệ thống mà cụm nội bộ chưa đủ GPU rảnh, thay vì đẩy ngay ra ngoài hay bắt đợi vô hạn, bộ lập lịch cấp cho j một khoảng thời gian chờ tối đa w*(j) tính bằng giờ. Trong khoảng thời gian [t_sub(j); t_sub(j) + w*(j)], công việc nằm trong hàng đợi nội bộ và lập tức vào chạy tại chỗ ngay khi cụm nhà trống đủ tài nguyên. Chỉ khi đồng hồ đếm ngược chạm w*(j) mà cụm vẫn chưa đủ máy, công việc mới hết hạn chờ và được chuyển sang đám mây công cộng để chạy nốt.",
    )
    _add_bullet(doc, "Đẩy ngay không chờ (No-Wait): ", "Đặt w*(j) = 0 cho mọi công việc. Phương án này đạt JCT trung bình nhỏ nhất có thể nên được dùng làm mốc tham chiếu độ trễ, nhưng không tiết kiệm được chi phí thuê ngoài cho các đơn rơi vào thời điểm bận.")
    _add_bullet(doc, "Chờ hằng số (Constant-Wait): ", "Đặt w*(j) = c giống nhau cho mọi công việc bất kể lớn nhỏ. Cách làm này thường giữ các đơn nhỏ rẻ tiền đợi quá lâu trong khi lại đẩy các đơn cực lớn lên đám mây quá sớm.")
    _add_bullet(doc, "Chờ theo tài nguyên (Resource-Wait, không dùng dự báo thời lượng): ", "Chỉ dựa vào nhu cầu tài nguyên tức thời sẵn có khi nộp đơn với hệ số điều chỉnh chung β >= 0 (lưu ý: trong các bảng đối chiếu cơ sở ở Chương 4, phiên bản chuẩn của Resource-Wait chỉ tính số GPU với W_CPU = 0, đạt 35,95% và 48,69% trên Helios; tác động khi cộng thêm trọng số CPU/53 được tách riêng tại kiểm toán C1 là 40,06% và 49,10%):")
    _add_equation(doc, "w*(j) = β · (∑_k W_k · r_jk)", "1.3")
    _add_bullet(doc, "Chờ theo chi phí ước tính (Compute-Wait): ", "Đây là quy tắc trung tâm của Starburst, đặt hạn chờ tỷ lệ thuận với tổng chi phí thuê đám mây dự kiến của công việc đó qua hệ số điều chỉnh α >= 0:")
    _add_equation(doc, "w*(j) = α · (∑_k W_k · r_jk) · t_hat_j", "1.4")
    _add_para(
        doc,
        "Về bản chất kinh tế học hàng đợi, quy tắc trong phương trình (1.4) giữ cho tỷ số giữa thời gian đợi và số tiền tiết kiệm tiềm năng bằng đúng hằng số α trên mọi công việc. Nhờ vậy, ngân sách thời gian chờ của cả hệ thống được dồn tập trung vào đúng những công việc tạo ra hóa đơn đám mây lớn nhất.",
    )

    _add_subsection(doc, "1.2.2. Cơ chế tự phát hiện công việc dài Star-Wait")
    _add_para(
        doc,
        "Trong nhiều cụm máy tính dùng chung thực tế, người quản trị không có sẵn ước lượng thời lượng đáng tin cậy ngay lúc công việc được nộp. Để khắc phục điểm yếu của Resource-Wait mà vẫn không cần bộ dự báo trước, nhóm tác giả Starburst đề xuất chính sách Star-Wait. Theo cơ chế này, khi cụm nội bộ thiếu chỗ, mọi công việc được cấp hạn chờ ban đầu bằng 0 để chạy ngay trên đám mây công cộng. Nếu công việc kết thúc trước ngưỡng thăm dò T_max = 15 phút = 0,25 giờ, công việc hoàn tất gọn trên đám mây mà không phải đợi. Ngược lại, nếu vượt quá 15 phút mà vẫn chưa xong, hệ thống nhận diện đây là một công việc dài tốn kém, tiến hành thu hồi (lưu trạng thái và giải phóng máy đám mây) để đưa công việc quay về hàng đợi cụm nội bộ với hạn chờ vòng hai. Trong công bố gốc [4] (Mục 4.3 và Phụ lục A.3), hạn chờ vòng hai có dạng tổng quát β_star · ∑ W_k · r_jk với β_star ≈ 3·β_r; trong bộ mô phỏng kiểm chứng của báo cáo, biến thể chuẩn chỉ tính số GPU và trừ bù 0,25 giờ thăm dò ban đầu:",
    )
    _add_equation(doc, "w_2(j) = 3,0 · max(0; β · GPUs_j − 0,25)  (giờ)", "1.5")
    _add_para(
        doc,
        "Nếu hết thời hạn w_2(j) mà cụm nội bộ vẫn chưa đủ chỗ, công việc mới được đẩy lại ra đám mây lần thứ hai để chạy cho tới khi kết thúc. Nhờ sàng lọc được hàng chục nghìn đơn ngắn dưới 15 phút ra khỏi hàng đợi nội bộ, Star-Wait đạt mức tiết kiệm rất cao trên mô phỏng tiêu chuẩn của bài báo. Hình 1.2 tóm tắt toàn bộ kiến trúc lập lịch hai tầng của Starburst cùng vị trí xuất hiện của hai khoảng trống thực tiễn.",
    )
    _add_figure(
        doc,
        "fig1_2_hybrid_architecture.png",
        "Hình 1.2: Sơ đồ kiến trúc luồng xử lý đám mây lai của Starburst: nhánh chạy tại cụm nội bộ, hàng đợi vượt hàng với hạn chờ w*(j), nhánh tràn tải đám mây và vòng thu hồi hai bước của Star-Wait, cùng vị trí hai khoảng trống thực tiễn cần giải quyết.",
    )

    _add_subsection(doc, "1.2.3. Lập lịch vượt hàng, ngân sách chờ mục tiêu và ví dụ tính số")
    _add_para(
        doc,
        "Song hành cùng các công thức xác định w*(j), Starburst áp dụng lập lịch vượt hàng (OO) để tránh tắc đầu hàng. Cần phân biệt hai khái niệm ngân sách trong báo cáo: trong công bố gốc [4], tỷ lệ ngân sách chờ P quy đổi thành quỹ thời gian chờ B = PTN/100 khi chuẩn hóa trên cụm nhiều tải; còn trong đánh giá biên Pareto ở Chương 4, báo cáo cắt trực tiếp đường đánh đổi tại trần phần trăm tăng JCT trung bình thực đo so với No-Wait (ví dụ +2% hoặc +5% JCT) và đối chiếu với phương án đóng băng tham số α, β từ tập kiểm định.",
    )
    _add_para(
        doc,
        "Một ví dụ tính số đơn giản giúp thấy rõ độ nhạy của công thức (1.4) khi đặt cùng α = 0,5 và xấp xỉ đơn giá bằng số GPU. Xét đơn X là một lần thử mã nhỏ dùng 1 GPU và chạy 3 phút (t_hat_X = 0,05 giờ), có tổng chi phí đám mây chỉ bằng 1 × 0,05 = 0,05 GPU-giờ; công thức (1.4) chỉ cấp hạn chờ w*(X) = 0,5 × 1 × 0,05 = 0,025 giờ, tức 1,5 phút, quá 1,5 phút lập tức đẩy ra ngoài để người dùng không bị kẹt. Trái lại, xét đơn Y là một lần huấn luyện lớn dùng 8 GPU trong 10 giờ (t_hat_Y = 10 giờ), tạo ra hóa đơn lên tới 8 × 10 = 80 GPU-giờ (đắt gấp 1.600 lần đơn X); khi đó hạn chờ được cấp lên tới w*(Y) = 0,5 × 8 × 10 = 40 giờ để ráng chờ cụm nội bộ trống máy. Trên cụm thực nghiệm 32 GPU ở mức tải s = 0,75 trong công bố gốc [4] (chạy thử một epoch để ước lượng thời lượng), Starburst giảm 80% chi phí đám mây với JCT tăng 5,7% (còn Star-Wait giảm 78% với JCT tăng 11,4%); trên mô phỏng tập Helios 48–80 nút (0,6 <= s < 1), mức tiết kiệm đạt 54,3%–91,3% với độ tăng JCT tối đa 5,3%.",
    )

    _add_section(doc, "1.3. Hai giả định thực tiễn cần kiểm chứng")
    _add_subsection(doc, "1.3.1. Khoảng trống 1: Giả định nhiễu đối xứng so với dự báo thực tế lúc nộp đơn")
    _add_para(
        doc,
        "Ở cụm thử nghiệm 32 GPU, nhóm tác giả dùng công cụ đo thử một epoch rồi nhân với tổng số epoch người dùng khai báo (sai số khoảng 13%), nhưng cách này chỉ áp dụng được khi hệ thống đọc được vòng lặp huấn luyện và biết tổng số epoch ngay từ đầu. Trong toàn bộ mô phỏng quy mô lớn (Hình 7 đến Hình 16), hệ thống sử dụng thẳng thời lượng thực t_j; chỉ riêng ở Phụ lục A.6 (Hình 19 của bài báo gốc), tác giả kiểm tra độ nhạy bằng cách cộng nhiễu Gaussian có độ lệch chuẩn tương đối e thuộc {25%; 50%; 100%}, tức eps_j ~ N(0, (e · t_j)^2) kèm phép cắt biên không âm t_hat_j = max(0, t_j + eps_j). Điểm bất cập của mô hình nhiễu nhân tạo này là phân phối đối xứng giữ nguyên kỳ vọng bằng t_j trước phép cắt biên tại 0: một công việc 100 giờ khi bị nhiễu vẫn giữ kỳ vọng xấp xỉ thực tế (và khi cắt giá trị âm ở e = 100%, bộ kiểm tra sinh 2.148 dự báo bằng 0 trong 13.183 đơn, đẩy tổng thời lượng dự báo lên gấp 1,099 lần thời lượng thật). Trái lại, ngoài thực tế khi vừa nộp đơn mà chưa can thiệp vào mã nguồn, mọi thuật toán hồi quy học máy thông thường đối diện với dữ liệu đuôi siêu dài đều có xu hướng kéo dự đoán về phía đa số công việc ngắn, gây ra sự sụt giảm có hệ thống chưa từng được phản ánh qua Phụ lục A.6.",
    )
    _add_subsection(doc, "1.3.2. Khoảng trống 2: Giả định thu hồi miễn phí và mọi công việc tạm dừng được")
    _add_para(
        doc,
        "Cơ chế Star-Wait giả định mọi công việc chạy quá 15 phút trên đám mây công cộng đều có thể bị dừng ngang tức thì, chỉ trả tiền chính xác tới giây cho đoạn 15 phút đã chạy rồi chuyển về cụm nhà với phụ trội lưu trạng thái và khởi động lại bằng 0 giây. Trong vận hành thực tế, nhiều tác vụ phân tích nhanh, dịch vụ suy luận hoặc phần mềm đóng gói sẵn không hỗ trợ lưu trạng thái tự động khi bị ép dừng. Kể cả khi hỗ trợ lưu trạng thái, việc ghi hàng chục gigabyte trọng số mô hình trên cụm nhiều GPU rồi nạp lại tại cụm nội bộ đều tiêu tốn thời gian chết và tiền thuê phụ trội tăng theo số GPU. Khi xuất hiện tỷ lệ công việc không thể tạm dừng hoặc chi phí thu hồi tỷ lệ thuận với kích thước công việc, vị thế áp đảo của Star-Wait cần được kiểm chứng lại trước các giải pháp dự báo không dùng thu hồi và các cơ chế lai có cổng lọc chi phí.",
    )

    # CHUONG 2
    _add_chapter(doc, "Chương 2. Tái lập và kiểm chứng thực nghiệm bài báo Starburst")
    _add_section(doc, "2.1. Dữ liệu, cấu hình mô phỏng và quy trình tái lập năm bước")
    _add_para(
        doc,
        "Để bảo đảm mọi cải tiến ở các chương sau đứng trên một nền tảng đối chứng chính xác, toàn bộ phần tái lập bài báo gốc được thực hiện trong môi trường tách biệt hoàn toàn khỏi lõi bộ mô phỏng nguyên bản skyburst tại phiên bản công bố công khai kèm bài báo tại hội nghị USENIX ATC 2024, không chỉnh sửa bất kỳ dòng mã lập lịch cốt lõi nào của tác giả. Hai bộ dữ liệu nhật ký vận hành cụm GPU công khai đi kèm nghiên cứu gốc được sử dụng nguyên trạng:",
    )
    _add_bullet(doc, "Helios Venus [1]: ", "Bộ dữ liệu cụm GPU nghiên cứu lớn (tập chuẩn tái lập dùng tới 170.384 công việc, trong khi tập trích lọc công việc hoàn thành phục vụ phân tích dự báo ở Chương 3 gồm 65.912 công việc có nhãn đầy đủ).")
    _add_bullet(doc, "Microsoft Philly [2]: ", "Bộ dữ liệu cụm đào tạo mạng nơ-ron sâu quy mô công nghiệp (dùng 300.000 công việc trong các lượt quét biên Pareto và độ dồn dập, hoặc 83.154 đến 83.140 công việc kết thúc thành công theo cấu hình từng hình vẽ).")
    _add_para(doc, "Quy trình tái lập tuân theo năm bước nối tiếp chặt chẽ nhằm kiểm soát sai số ngay từ khâu nhập liệu đến khâu đối chiếu hình học:")
    _add_bullet(doc, "Bước 1 – Chuẩn hóa cấu hình và tài liệu đối chiếu: ", "Toàn bộ hạt giống ngẫu nhiên, số lượng công việc, hệ số tải, kích thước cụm, danh sách chính sách và số lượng công việc làm nóng hàng đợi ban đầu được đối chiếu trực tiếp từ các kịch bản thí nghiệm công bố của Starburst. Bản in PDF chính thức của bài báo Starburst tại kỷ yếu USENIX ATC 2024 được dùng làm chuẩn đối chiếu cố định cho mọi đồ thị.", numbered=True)
    _add_bullet(doc, "Bước 2 – Điều phối thực nghiệm quy mô lớn tự động theo lô: ", "Hệ thống điều phối tự động lần lượt chạy toàn bộ các lưới tham số cho từng hình, lưu nhật ký và điểm phục hồi (checkpoint) cho mỗi tổ hợp nhằm tránh chạy sót hoặc trùng lặp cấu hình.", numbered=True)
    _add_bullet(doc, "Bước 3 – Kiểm tra nhất quán nội bộ: ", "Toàn bộ các điểm phục hồi sau chạy được kiểm tra tự động về số lượng cấu hình hoàn tất, tính hữu hạn của các đại lượng đo và sự khớp nhau giữa nhật ký từng công việc với các chỉ số tổng hợp JCT và chi phí đám mây.", numbered=True)
    _add_bullet(doc, "Bước 4 – Trích xuất nét vector từ PDF và đo khoảng cách hình học chuẩn hóa: ", "Thay vì so sánh bằng mắt thường qua ảnh chụp rời rạc, báo cáo dùng công cụ đọc trực tiếp các chuỗi tọa độ đường cong vector nhúng bên trong tệp PDF bài báo gốc, vẽ chồng kết quả mô phỏng tái lập lên đúng khung trục của từng hình và tính khoảng cách hình học hai chiều lớn nhất đã chuẩn hóa theo biên khung trục (giá trị bằng 0 tương ứng với hai nét trùng khít tuyệt đối).", numbered=True)
    _add_bullet(doc, "Bước 5 – Phân bậc kết luận minh bạch: ", "Mỗi hình được đánh giá qua bốn bậc từ chạy đủ cấu hình, kiểm tra nội bộ, so xu hướng định tính đến đối chiếu tọa độ vector cụ thể, đồng thời ghi nhận trung thực cả những sai lệch cục bộ còn tồn tại.", numbered=True)

    _add_section(doc, "2.2. Phạm vi bốn nhóm thí nghiệm Hình 7–16 và quy ước chuẩn hóa")
    _add_para(
        doc,
        "Khi kiểm tra mã nguồn công bố của Starburst, báo cáo ghi nhận tên tệp kịch bản ở một vài nơi có chỉ số lệch so với số thứ tự hình trên bản in cuối cùng (ví dụ kịch bản mang tên hình 14 thực chất sinh dữ liệu cho thí nghiệm độ dồn dập khi đến tại Hình 15). Bên cạnh đó, dù nhãn trục tung trên một vài đồ thị gốc ghi ký hiệu tiền tệ, mã vẽ thực tế trong sổ tay phân tích của tác giả chia toàn bộ chuỗi chi phí cho giá trị lớn nhất của tập dữ liệu vẽ đó để chuẩn hóa trục tung về đoạn [0; 1]. Toàn bộ phép tái lập và đối chiếu trong báo cáo tuân thủ đúng công thức chuẩn hóa này. Bảng 2.1 tóm tắt phạm vi bốn nhóm thí nghiệm mô phỏng chính từ Hình 7 đến Hình 16 của bài báo gốc.",
    )
    _add_uet_table(
        doc,
        ["Nhóm hình", "Nội dung khoa học và quy mô tham số thực nghiệm"],
        [
            ["Hình 7 – 8", "Hiệu quả tổng thể theo kích thước cụm (160 cấu hình cho mỗi tập Helios và Philly) và đường biên đánh đổi Pareto chi phí – JCT (80 cấu hình Philly, 73 cấu hình Helios; 300.000 công việc mỗi lượt)."],
            ["Hình 9 – 11", "Khảo sát vai trò từng chính sách chờ (156 cấu hình), đường biên so sánh các chính sách (88 cấu hình) và tác động cô lập của lập lịch vượt hàng OO (74 cấu hình tổng hợp; 224 cấu hình trên 83.154 công việc Philly)."],
            ["Hình 12 – 13", "Phân tích độ trễ đuôi phân vị thứ 90 và 99 của thời gian chờ và JCT (96 cấu hình, 170.384 công việc Helios) và ảnh hưởng của ngân sách chờ mục tiêu P% (56 cấu hình Helios; 53 cấu hình Philly)."],
            ["Hình 14 – 16", "Độ bền trước trễ di chuyển dữ liệu +15 phút (192 cấu hình), độ dồn dập khi đến CV trong {1; 2; 4; 8} (208 cấu hình), các quy tắc xếp hàng (FCFS/SJF/EDF) và thuật toán đóng gói tài nguyên (First-Fit so với Best-Fit)."],
        ],
        caption="Bảng 2.1: Phạm vi bốn nhóm thí nghiệm mô phỏng từ Hình 7 đến Hình 16 của bài báo Starburst được tái lập đầy đủ và đối chiếu theo đúng chuẩn hóa của mã nguồn công bố.",
        font_pt=10.5,
    )

    _add_section(doc, "2.3. Kết quả đối chiếu tọa độ vector và phân tích sai khác")
    _add_para(
        doc,
        "Bảng 2.2 tổng hợp toàn bộ kết quả kiểm tra cho 14 chuỗi đối chiếu thuộc 10 hình mô phỏng (Hình 7 đến Hình 16). Các con số sai số được báo cáo theo khoảng cách hình học chuẩn hóa cực đại giữa đường cong tái lập và đường vector gốc trích từ tệp PDF công bố.",
    )
    _add_uet_table(
        doc,
        ["Hình / Thí nghiệm", "Quy mô đã chạy", "K/c cực đại", "Ghi chú đối chiếu"],
        [
            ["Hình 7 – Helios", "160 cấu hình (170.384 việc, 32 mức)", "5,20 × 10^-9", "Tại 64 nút: giảm 67,45% chi phí, tăng 1,95% JCT"],
            ["Hình 7 – Philly", "32 mức nút × 5 chính sách", "4,74 × 10^-9", "Trùng khớp hoàn toàn với bài báo"],
            ["Hình 8 – Pareto Philly", "80/80 cấu hình (300.000 việc/lượt)", "2,97 × 10^-9", "Kiểm 153 tệp, lệch JCT <= 6,68 × 10^-12 giờ"],
            ["Hình 8 – Pareto Helios", "73/73 cấu hình (300.000 việc/lượt)", "1,16 × 10^-2", "Lệch vài điểm biên không dùng dự báo"],
            ["Hình 9 – Chính sách chờ", "156/156 cấu hình (300.000 việc/lượt)", "7,42 × 10^-9", "Trùng khớp xu hướng và tọa độ"],
            ["Hình 10a – Pareto", "88/88 cấu hình (300.000 việc/lượt)", "2,98 × 10^-3", "Constant-Wait: 18 đỉnh tái lập so với 17 đỉnh PDF"],
            ["Hình 10b – Pareto OO", "74/74 cấu hình (300.000 việc/lượt)", "8,63 × 10^-2", "Lệch chuẩn hóa ở Star-Wait (tắt OO)"],
            ["Hình 11 – Cô lập OO", "224/224 cấu hình (83.154 việc Philly)", "7,93 × 10^-9", "Trùng khớp cả có OO và tắt OO"],
            ["Hình 12 – Đuôi P90/P99", "96/96 cấu hình (170.384 việc Helios)", "0,00–6,73 × 10^-9", "Bốn khung hình trùng tọa độ vector"],
            ["Hình 13 – Ngân sách Helios", "56/56 cấu hình", "4,88 × 10^-9", "Trùng khớp cả ba đường cong"],
            ["Hình 13 – Ngân sách Philly", "53/53 cấu hình (300.000 việc/lượt)", "4,30 × 10^-2", "Hai đường chính sát; nhánh phụ lệch vài đỉnh"],
            ["Hình 14 – Trễ dữ liệu", "192/192 cấu hình (83.154 việc Philly)", "5,64 × 10^-9", "Trùng khớp cả có và không có trễ +15 phút"],
            ["Hình 15 – Độ dồn dập CV", "208/208 cấu hình (300.000 việc/lượt)", "9,10 × 10^-9", "Tái hiện đủ CV thuộc {1; 2; 4; 8}"],
            ["Hình 16 – Xếp hàng", "FCFS/SJF/EDF và First/Best-Fit", "4,72–5,93 × 10^-9", "Khẳng định tính ổn định khi bật OO"],
        ],
        caption="Bảng 2.2: Kết quả tái lập và đối chiếu tọa độ vector trực tiếp cho Hình 7 đến Hình 16 so với bản in PDF bài báo Starburst. Cột K/c cực đại đo khoảng cách hình học hai chiều lớn nhất đã chuẩn hóa theo kích thước khung trục đồ thị.",
        font_pt=9.8,
    )
    _add_para(
        doc,
        "Từ Bảng 2.2, toàn bộ 14 chuỗi đối chiếu tách thành hai nhóm rõ rệt. Nhóm thứ nhất gồm 10 trên 14 chuỗi đạt sai số hình học chuẩn hóa từ 0,00 đến 9,10 × 10^-9, tức mức sai số dấu phẩy động không thể phân biệt bằng mắt thường. Điều này xác nhận rằng logic mô phỏng rời rạc đang chạy tái hiện chính xác từng phép tính trong bản công bố gốc. Nhóm thứ hai gồm 4 chuỗi có sai lệch chuẩn hóa từ 2,98 × 10^-3 đến 8,63 × 10^-2, tập trung ở một số điểm biên của nhánh không dùng bộ dự báo thời lượng, nhánh tắt lập lịch vượt hàng OO hoặc sự chênh lệch đúng một đỉnh khi trích xuất đường gấp khúc từ tệp PDF ở Constant-Wait. Những sai lệch cục bộ này không làm thay đổi thứ tự xếp hạng hay các kết luận định tính của bài báo, nhưng vẫn được ghi nhận nguyên trạng để đảm bảo tính minh bạch.",
    )
    _add_para(
        doc,
        "Hình 2.1 minh họa trực tiếp phép chồng nét vector cho Hình 7 trên tập Helios (160 cấu hình, 170.384 công việc). Bố cục hai hàng × hai cột giúp quan sát rõ bốn thước đo theo số nút và hệ số tải cụm: tỷ lệ tiết kiệm chi phí chuẩn hóa, phần trăm tiết kiệm, JCT trung bình và độ tận dụng GPU. Đường liền hoặc chấm biểu thị kết quả mô phỏng tái lập, còn đường đứt là nét vector trích trực tiếp từ tệp PDF bài báo gốc.",
    )
    _add_figure(doc, "fig2_1_repro_fig7_helios.png", "Hình 2.1: Đối chiếu chồng nét vector trực tiếp cho Hình 7 trên tập Helios Venus (160 cấu hình, 170.384 công việc; khoảng cách chuẩn hóa cực đại 5,20 × 10^-9): (a) tiết kiệm chi phí chuẩn hóa; (b) phần trăm tiết kiệm chi phí; (c) JCT trung bình; (d) mức tận dụng GPU.")
    _add_para(
        doc,
        "Có thể nhận thấy hai lớp đường cong trên Hình 2.1 chồng khít lên nhau trên toàn miền khảo sát. Đường biểu diễn cho thấy ba vùng vận hành rõ rệt: khi tải cụm rất cao (hệ số tải s lớn), cụm nội bộ nhanh chóng đầy nên tỷ lệ tiết kiệm bị giới hạn; khi đi vào vùng tải vừa (chẳng hạn tại cấu hình 64 nút trên Helios, Starburst giảm được 67,45% chi phí đám mây trong khi JCT trung bình chỉ tăng 1,95%); và khi cụm dư công suất lớn, phần lớn các chính sách đều tiệm cận mức tiêu thụ đám mây rất thấp. Tương tự trên tập Microsoft Philly (32 mức nút × 5 chính sách), Hình 2.2 xác nhận bộ mô phỏng tái hiện trọn vẹn xu hướng và từng đỉnh đường cong công bố ở sai số hình học chuẩn hóa 4,74 × 10^-9.",
    )
    _add_figure(doc, "fig2_2_repro_fig7_philly.png", "Hình 2.2: Đối chiếu chồng nét vector trực tiếp cho Hình 7 trên tập Microsoft Philly (32 mức nút × 5 chính sách; khoảng cách chuẩn hóa cực đại 4,74 × 10^-9), cho thấy hai lớp đường cong khớp khít trên toàn miền tải cụm.")
    _add_para(
        doc,
        "Tiếp theo, Hình 2.3 kiểm chứng đường cong đánh đổi Pareto cho Hình 8 trên cả hai tập Helios (73/73 cấu hình) và Microsoft Philly (80/80 cấu hình, 300.000 công việc mỗi lượt chạy). Ở đồ thị này, trục ngang đo JCT trung bình tính bằng giờ (càng về bên trái người dùng đợi càng ít), còn trục dọc đo chi phí thuê đám mây chuẩn hóa về đoạn [0; 1] (càng xuống thấp càng tiết kiệm).",
    )
    _add_figure(doc, "fig2_3_repro_fig8_pareto.png", "Hình 2.3: Đối chiếu chồng nét trực tiếp cho Hình 8 Pareto Chi phí – JCT trên cả hai bộ dữ liệu: (a) Helios Venus (73/73 cấu hình, lệch vài điểm biên không dùng dự báo 1,16 × 10^-2); (b) Microsoft Philly (80/80 cấu hình, khoảng cách cực đại 2,97 × 10^-9).", width_in=5.95)
    _add_para(
        doc,
        "Đồ thị trên Hình 2.3 mang hình dạng chữ L đặc trưng của thuật toán Starburst trên cả hai cụm: chỉ với mức tăng JCT rất nhỏ ngay gần mép trái, chi phí đám mây chuẩn hóa của Starburst và Starburst No-TE đã giảm xuống gần sát trục hoành, còn Constant-Wait gần như đi ngang ở phía trên vì giữ chờ đồng đều làm tắc các công việc nhỏ. Cần lưu ý rằng chỉ một vài điểm biên trên nhánh không dùng dự báo ở Helios xuất hiện sai khác hình học cục bộ (1,16 × 10^-2) mà vẫn bảo toàn nguyên thứ hạng đánh đổi. Sang nhóm thí nghiệm tách yếu tố thành phần, Hình 2.4 đối chiếu trực tiếp Hình 9 (156 cấu hình quét tải) và Hình 10 (88 cấu hình biên các chính sách cùng 74 cấu hình bật/tắt OO).",
    )
    _add_figure(doc, "fig2_4_repro_fig9_10_waiting.png", "Hình 2.4: Đối chiếu chồng nét vector cho Hình 9 (156 cấu hình, phía trên) và Hình 10 (88 cấu hình biên các chính sách bên trái, 74 cấu hình bật/tắt OO bên phải phía dưới), xác nhận Compute-Wait và Star-Wait dẫn đầu rõ rệt trong vùng tải s trong [0,8; 1,2].")
    _add_para(
        doc,
        "Kết quả ở Hình 2.4 chứng minh vai trò quyết định của quy tắc cân bằng thời gian chờ theo tổng chi phí: ở cả Hình 9 lẫn Hình 10(a), Compute-Wait và Star-Wait tách biệt hẳn lên phía trên Resource-Wait, Runtime-Wait và Constant-Wait trong vùng tải vừa đến bão hòa; còn Hình 10(b) cho thấy khi tắt lập lịch vượt hàng OO, đường đánh đổi bị đẩy lùi mạnh lên góc trên bên phải do hiện tượng tắc đầu hàng kéo dài thời gian đợi trung bình. Tác động cô lập của OO trên tập thực tế Philly và phân vị trễ đuôi P90/P99 trên Helios được kiểm chứng tiếp trong Hình 2.5.",
    )
    _add_figure(doc, "fig2_5_repro_fig11_12_oo_tail.png", "Hình 2.5: Đối chiếu chồng nét vector cho Hình 11 (cô lập tác động OO trên 224 cấu hình Philly, phía trên) và Hình 12 (phân vị độ trễ JCT P90 và P99 trên 96 cấu hình Helios, phía dưới), đạt khoảng cách chuẩn hóa ở mức 0,00–7,93 × 10^-9.")
    _add_para(
        doc,
        "Trên Hình 2.5, bốn chuỗi P90/P99 và các cặp bật/tắt OO trùng khít ở mức dấu phẩy động (0,00–7,93 × 10^-9), khẳng định OO giúp triệt tiêu độ trễ đuôi cho phần lớn công việc nhỏ mà không tăng chi phí thuê ngoài. Ngược lại, nếu thiếu OO, thời gian hoàn thành phân vị P99 bị kéo giãn gấp nhiều lần mỗi khi cụm gặp một công việc kích thước lớn đứng đầu hàng. Tiếp theo, Hình 2.6 đối chiếu tác động của tỷ lệ ngân sách thời gian chờ P% (Hình 13) trên cả hai tập dữ liệu.",
    )
    _add_figure(doc, "fig2_6_repro_fig13_budget.png", "Hình 2.6: Đối chiếu chồng nét vector cho Hình 13 (ảnh hưởng của ngân sách thời gian chờ P%): (a) Helios (56/56 cấu hình, sai số 4,88 × 10^-9); (b) Philly (53/53 cấu hình, hai đường chính trùng sát, nhánh No-TE lệch nhẹ tại vài đỉnh).", width_in=5.95)
    _add_para(
        doc,
        "Nhóm thí nghiệm độ bền hệ thống cuối cùng được kiểm chứng qua Hình 2.7 và Hình 2.8: ở Hình 2.6, việc nới rộng ngân sách chờ P% giúp tăng dần tiết kiệm trước khi chạm ngưỡng bão hòa dung lượng nội bộ; tiếp đó Hình 2.7 đặt song song Hình 14 (ảnh hưởng trễ di chuyển dữ liệu +15 phút khi đẩy lên đám mây) và Hình 15 (độ dồn dập khi công việc đến theo hệ số biến thiên CV thuộc {1; 2; 4; 8}).",
    )
    _add_figure(doc, "fig2_7_repro_fig14_15_gravity_burst.png", "Hình 2.7: Đối chiếu chồng nét vector cho Hình 14 (192 cấu hình trễ di chuyển dữ liệu +15 phút, phía trên) và Hình 15 (208 cấu hình độ dồn dập CV trong {1; 2; 4; 8}, phía dưới), cho thấy sai số hình học chuẩn hóa chỉ từ 5,64 × 10^-9 đến 9,10 × 10^-9.")
    _add_para(
        doc,
        "Hình 2.7 khẳng định rằng khi có trễ truyền dữ liệu (+15 phút) hoặc luồng việc đến dồn dập (CV = 8), việc giữ công việc ở lại cụm nội bộ mang lại mức tiết kiệm vượt trội do tránh trả phí truyền tải và chênh lệch cao điểm. Đặc biệt trên Hình 15, cả bốn đường cong biến thiên CV về chi phí chuẩn hóa và JCT trung bình đều trùng khít tới 9,10 × 10^-9. Hình 2.8 khép lại phần đối chứng bằng thí nghiệm thay đổi quy tắc xếp hàng (FCFS, SJF, EDF) và chiến lược đóng gói tài nguyên (First-Fit so với Best-Fit).",
    )
    _add_figure(doc, "fig2_8_repro_fig16_sched_binpack.png", "Hình 2.8: Đối chiếu chồng nét vector cho Hình 16: (a) các quy tắc xếp hàng FCFS, SJF, EDF dưới lập lịch vượt hàng OO; (b) các chiến lược đóng gói First-Fit và Best-Fit, khẳng định tính bất biến của Starburst (4,72–5,93 × 10^-9).", width_in=5.95)
    _add_para(
        doc,
        "Tổng hợp toàn bộ tám bộ đồ thị từ Hình 2.1 đến Hình 2.8 cho thấy Compute-Wait và Star-Wait duy trì ưu thế ổn định qua mọi quy tắc xếp hàng và đóng gói khi bật OO, xác nhận nền tảng mô phỏng hoàn toàn đủ tin cậy để triển khai các thí nghiệm điều tra ở Chương 3 và Chương 4.",
    )

    # CHUONG 3
    _add_chapter(doc, "Chương 3. Phân tích dữ liệu, phương pháp đề xuất và thiết kế kiểm chứng")
    _add_section(doc, "3.1. Đặc trưng phân phối đuôi dài và bài học từ năm hướng thử nghiệm trước")
    _add_subsection(doc, "3.1.1. Phân tích thống kê dữ liệu công việc GPU thực tế")
    _add_para(
        doc,
        "Để hiểu vì sao việc dự báo thời lượng chạy ngay tại giây phút nộp đơn lại làm khó nhiều bộ lập lịch thông minh, báo cáo phân tích toàn bộ 246.708 bản ghi trong nhật ký vận hành của cụm Helios Venus [1] và trích lọc 65.912 công việc GPU đã kết thúc thành công (có thời lượng dương). Phân tích định lượng bộc lộ ba tính chất thống kê cực đoan của dòng công việc trí tuệ nhân tạo:",
    )
    _add_bullet(doc, "Số lượng GPU yêu cầu hầu như không mang thông tin về thời lượng: ", "Tương quan xếp hạng Spearman giữa số GPU yêu cầu và thời lượng chạy thực tế chỉ đạt 0,0483 (tương quan tuyến tính Pearson là 0,0761). Ngay cả khi xét riêng 34.090 công việc dùng cấu hình phần cứng y hệt nhau (1 GPU, 1 CPU, 1 nút máy), nhóm 10% ngắn nhất kết thúc dưới 38 giây, một nửa số công việc xong dưới 4 phút 27 giây, nhưng nhóm 10% dài nhất lại kéo dài trên 3 giờ 23 phút.", numbered=True)
    _add_bullet(doc, "Chi phí tập trung cực đoan theo quy luật Pareto: ", "Trên toàn tập Helios Venus, chỉ 1% công việc lớn và dài nhất đã chiếm tới 61,3% tổng GPU-giờ toàn hệ thống; tốp 5% chiếm 88,8%; và nhóm 10% đắt nhất chiếm tới 96,4% tổng GPU-giờ (tương ứng 97,60% chi phí mô hình hóa có trọng số GPU + CPU/53 trên tập kiểm tra). Nói cách khác, gần như toàn bộ hóa đơn đám mây do một thiểu số dưới 10% công việc quyết định.", numbered=True)
    _add_bullet(doc, "Phân loại nhị phân dễ hơn nhiều so với giữ đúng độ lớn vùng đuôi: ", "Khi quy về bài toán phân loại “công việc có chạy lâu hơn 15 phút hay không” trên 19.774 công việc, một quy tắc thống kê lịch sử người dùng đơn giản đã đạt diện tích dưới đường cong thu nhận (ROC-AUC) là 0,786, gần sát mô hình rừng ngẫu nhiên đầy đủ đặc trưng (0,793). Tuy nhiên, để công thức chờ theo chi phí (1.4) hoạt động đúng, bộ dự báo không thể chỉ trả lời đúng hay sai ngưỡng 15 phút mà phải giữ được tỷ lệ độ lớn tương đối t_hat_j trên nhóm đuôi dài 10% khổng lồ.", numbered=True)

    _add_subsection(doc, "3.1.2. Bài học kiến trúc từ năm hướng thử nghiệm trước đó")
    _add_para(
        doc,
        "Trước khi đi đến giải pháp cuối cùng, nhóm đã kiểm chứng đối chứng năm hướng tiếp cận học tăng cường và tối ưu hóa phổ biến trong các nghiên cứu gần đây (số liệu định lượng chi tiết của cả năm thí nghiệm được trình bày đầy đủ tại Phụ lục B, Bảng B.1). Năm hướng gồm: (i) dùng mạng học tăng cường chọn trực tiếp mức chờ rời rạc trong tập {0; 1; 5; 10; 15} phút; (ii) dùng học tăng cường chọn quy tắc đặt máy trên cụm nội bộ; (iii) bắt chước có điều kiện hành vi lập lịch; (iv) ghép và tái sử dụng máy ảo trên đám mây công cộng; và (v) dùng mô hình ngôn ngữ lớn chọn ngân sách chờ.",
    )
    _add_para(
        doc,
        "Không một hướng nào trong năm hướng trên vượt qua được quy tắc giải tích tinh gọn của Starburst, qua đó rút ra hai bài học kiến trúc quan trọng. Thứ nhất, tín hiệu thưởng cuối phiên bị trễ (delayed credit assignment) khiến các thuật toán học tăng cường hay mô hình ngôn ngữ lớn rất khó cân bằng ngân sách chờ dài hạn: tác nhân học tăng cường đẩy thời gian chờ lãng phí lên 45,0 so với 17,35 job-phút mà không rút ngắn được tổng thời gian hoàn thành, còn mô hình bắt chước tự đẩy sớm ở 83,35% bước quyết định khiến hóa đơn đám mây vọt tăng +135,7%. Thứ hai, mức tiết kiệm 9,1%–12,2% ghi nhận ở thí nghiệm tái sử dụng máy ảo thực chất đến từ việc chọn đúng cỡ máy ảo thay cho gói cố định 8 GPU, còn phần ghép nối và tái sử dụng lại máy ảo chỉ đóng góp chưa tới 0,01%. Hai phát hiện thực nghiệm này định hướng trực tiếp cho thiết kế của báo cáo: thay thế mạng học tăng cường nặng nề bằng bộ điều khiển phản hồi tuyến tính gọn nhẹ (Mục 3.4) và tách bạch tác động của kích cỡ máy ảo rời rạc kèm độ trễ khởi động.",
    )

    _add_section(doc, "3.2. Phân chia dữ liệu theo thời gian và trích xuất đặc trưng nhân quả")
    _add_para(
        doc,
        "Một dự báo tại lúc nộp việc chỉ có giá trị vận hành nếu được tính hoàn toàn từ những thông tin đã có sẵn ở thời điểm đó. Để hình dung yêu cầu chống rò rỉ tương lai này, hãy xét lúc 10h00 khi một người dùng nộp đơn mới J. Giả sử người này trước đó có ba phiếu: phiếu thứ nhất nộp lúc 08h00 và chạy xong lúc 09h30 (< 10h00); phiếu thứ hai nộp lúc 08h30 và chạy xong lúc 09h55 (< 10h00); phiếu thứ ba nộp lúc 09h40 nhưng tận 11h20 mới hoàn tất (>= 10h00). Tại thời điểm 10h00, phiếu thứ ba vẫn đang chạy dở trên cụm nên thời lượng cuối cùng của nó chưa tồn tại. Vì vậy, hệ thống chỉ được phép đưa phiếu 1 và phiếu 2 vào thống kê lịch sử cho đơn J, tuyệt đối loại trừ phiếu 3.",
    )
    _add_bullet(doc, "Chia tập ngặt theo trình tự thời gian nộp đơn: ", "Toàn bộ 65.912 công việc của tập Helios Venus được chia thành ba đoạn nối tiếp: 39.547 công việc huấn luyện (26/03/2020–29/07/2020), 13.182 công việc kiểm định (29/07/2020–03/09/2020) và 13.183 công việc kiểm tra cuối cùng (03/09/2020–27/09/2020). Toàn bộ tập kiểm tra được niêm phong cho tới khi mọi tham số mô hình và ngưỡng lọc đã chốt xong trên tập kiểm định. Sau giai đoạn làm nóng đối xứng 1.000 công việc ở hai đầu, bộ mô phỏng chính chấm 11.184 công việc (gồm điểm biên) còn động cơ mở rộng Mô-đun A chấm 11.183 công việc.")
    _add_bullet(doc, "Trích xuất đặc trưng nhân quả bằng hàng đợi ưu tiên (min-heap): ", "Quy trình tách biệt hai tầng: tầng một chỉ dùng thông tin có sẵn tại giây phút nộp đơn (mã người dùng, hàng đợi ảo, số GPU và CPU yêu cầu, giờ trong ngày, thứ trong tuần và lịch sử quá khứ); tầng hai đưa dự báo t_hat_j vào chính sách lập lịch. Thuật toán sắp xếp công việc theo mốc kết thúc trong min-heap (độ phức tạp O(N log N)); trước khi tính đặc trưng cho đơn J, hệ thống chỉ rút ra những công việc đã hoàn tất nhỏ hơn ngặt thời điểm nộp của J để cập nhật thống kê trượt.")
    _add_bullet(doc, "Xử lý chặt các công việc vắt qua ranh chia tập: ", "Những công việc nộp trước mốc cắt nhưng kết thúc sau mốc cắt (64 công việc tại ranh huấn luyện/kiểm định và 59 công việc tại ranh kiểm định/kiểm tra trên Helios) bị loại khỏi thống kê lịch sử của min-heap; kiểm toán C2 còn kiểm tra riêng tác động khi loại hẳn các công việc vắt qua mốc cắt (59 đơn Helios và 234 đơn Philly) ra khỏi khâu chốt ngưỡng cổng lọc τ_q.")

    _add_section(doc, "3.3. Dự báo bảo toàn đuôi và các cơ chế lập lịch đề xuất")
    _add_para(
        doc,
        "Khi cụm nội bộ hết GPU, Starburst phải quyết định giữ công việc trong hàng đợi hay chuyển ngay lên đám mây. Với hai công việc cần cùng số GPU, việc chạy lâu hơn có thể phát sinh hóa đơn cao hơn nhiều. Báo cáo dùng thông tin có tại thời điểm nộp để dự báo thời lượng chạy, rồi dùng dự báo đó để tính hạn chờ và chọn những việc đáng giữ lại. Các tiểu mục sau giải thích vì sao việc đánh giá thấp nhóm chạy lâu có thể làm thay đổi quyết định này.",
    )
    _add_subsection(doc, "3.3.1. Lựa chọn hàm mục tiêu trên dữ liệu lệch phải cực đoan")
    _add_para(
        doc,
        "Trên tập Helios Venus, thời lượng chạy trung vị chỉ là 4,42 phút trong khi thời lượng trung bình của nhóm 10% công việc dài nhất lên tới 1.549,8 phút (gấp khoảng 350 lần trung vị). Nếu hàm mất mát tối ưu sai số nhỏ trên hàng vạn việc ngắn nhưng lại đánh giá quá thấp số ít việc cực dài, bộ lập lịch sẽ đẩy nhầm những đơn đắt nhất lên đám mây:",
    )
    _add_bullet(doc, "Trung vị lịch sử phân cấp (không dùng học máy): ", "Lấy trung vị theo cấp ưu tiên từ cặp người dùng–số GPU, đến người dùng, hàng đợi và toàn cục. Nếu một người dùng chạy chín công việc 5 phút và một công việc 1.000 phút, trung vị vẫn là 5 phút nên bỏ sót toàn bộ công việc đắt nhất.")
    _add_bullet(doc, "Trung bình lịch sử làm trơn Bayes (không dùng học máy): ", "Dùng trung bình số học có trọng số làm trơn phân cấp mu_hat = (n·y_bar + m·mu_cha)/(n + m) (chọn m = 20 trên tập kiểm định Helios), giữ được dấu vết của các đơn dài trong quá khứ.")
    _add_bullet(doc, "Hồi quy CatBoost tối ưu sai số bình phương trên không gian logarit: ", "Việc tối ưu bình phương sai số trên log(1 + t) khiến giá trị hoàn nguyên hướng tới exp(E[log(1 + t) | x]) − 1 (gần trung bình nhân) thay vì trung bình số học có điều kiện E[t | x]. Mô hình vẫn xếp hạng tương đối rất tốt, nhưng nén trung bình nhóm 10% dài nhất từ 1.549,8 phút xuống chỉ còn 134,5 phút.")
    _add_bullet(doc, "Hồi quy CatBoost kèm hiệu chỉnh phương sai và hồi quy phân vị 80%: ", "Biến thể hiệu chỉnh log-chuẩn t_hat_j = exp(mu(x_j) + 0,5·min(sigma^2(x_j), 4)) − 1 khắc phục một phần sự co nén nhưng phương sai sigma^2 bị bão hòa ở vùng đuôi rất dài; còn hồi quy phân vị 80% chưa theo kịp độ dốc ở vùng 95%–99%.")
    _add_bullet(doc, "Hồi quy CatBoost-Tweedie [3, 5]: ", "Mô hình phân tán lũy thừa Tweedie với tham số phương sai 1 < p < 2 (p = 1,5 trên Helios và p = 1,7 trên Philly) huấn luyện trực tiếp trên thang thời gian thực, hướng tới E[t | x] mà không bị phép biến đổi logarit kéo tụt mạnh vùng đuôi. Dù vậy, trên dữ liệu thực tế Tweedie vẫn dự báo thấp nhóm việc rất dài (Tweedie tail shrinkage) — ví như một chiếc thước vẫn cho biết vật nào dài hơn nhưng làm khoảng cách giữa những vật dài nhất trông nhỏ đi (trung bình nhóm 10% dài nhất đạt 521,4 so với 1.549,8 phút thực tế).")

    _add_subsection(doc, "3.3.2. Hiệu chỉnh lũy thừa cho hạn chờ")
    _add_para(
        doc,
        "Nếu bộ dự báo vẫn phân biệt được việc dài với việc ngắn nhưng lại làm khoảng cách giữa chúng trông nhỏ hơn thực tế, ta có thể nới lại khoảng cách đó ngay trong công thức tính hạn chờ thay vì thay toàn bộ mô hình. Để giữ nhóm việc đắt nhất lâu hơn mà không làm chậm nhóm việc ngắn, báo cáo mở rộng công thức chờ (1.4) bằng một số mũ lũy thừa γ được chọn hoàn toàn trên tập kiểm định trong tập {1,0; 1,3; 1,6; 2,0} (chọn γ = 1,6 cho CatBoost-Tweedie):",
    )
    _add_equation(doc, "w*(j) = α · (∑_k W_k · r_jk) · (t_hat_j)^γ", "3.1")
    _add_para(
        doc,
        "trong đó t_hat_j được cố định đơn vị là giờ (vì khi γ ≠ 1, việc đổi đơn vị từ giờ sang phút sẽ làm thay đổi tỷ lệ quy đổi của hệ số α).",
        indent=False,
    )

    _add_subsection(doc, "3.3.3. Quy tắc chọn việc đáng giữ chờ và cơ chế lai chọn lọc")
    _add_para(
        doc,
        "Trong cơ chế Star-Wait gốc, mọi việc bị tràn đều lên đám mây chạy thăm dò 15 phút; nếu quá 15 phút chưa xong, bộ lập lịch mới đưa việc về cụm nội bộ. Cách làm này chỉ đáng tiền khi khoản tiết kiệm tiềm năng đủ bù phụ phí chuyển việc. Nếu giữ chờ ban đầu quá rộng (chỉ lọc t_hat_j > 0,25 giờ), hệ thống sẽ giữ tới 69,4% công việc ở CatBoost-Tweedie và 79,9% ở trung bình lịch sử, làm hàng vạn việc nhỏ 1 GPU xếp hàng chờ oan. Để khắc phục, báo cáo thiết kế quy tắc chọn việc đáng giữ chờ (Selective Cost Gate): công việc chỉ được cấp hạn chờ ban đầu w_1(j) = r_init · α · r_j · t_hat_j khi vừa được dự báo chạy đủ lâu (t_hat_j > 0,25 giờ), vừa có chi phí ước tính đủ cao (C_hat_j = r_j · t_hat_j >= τ_q), với τ_q là ngưỡng phân vị tốp q% khóa từ tập kiểm định (q thuộc {10; 20; 30} và r_init thuộc {0,1; 0,25; 0,5}). Mọi việc dưới ngưỡng được chuyển thẳng sang luồng Star-Wait và chỉ được bộ lập lịch đưa về cụm nội bộ với hạn chờ vòng hai nếu chạy quá 15 phút:",
    )
    _add_equation(doc, "w_2(j) = 3,0 · max(0; β · GPUs_j − 0,25)", "3.2")
    _add_para(
        doc,
        "Về hạch toán trong mô phỏng mở rộng, nếu công việc quay về sau 15 phút và hoàn tất tại cụm nội bộ, hệ thống tính 15 phút tiền đám mây cộng phụ phí đưa việc về; nếu hết hạn w_2(j) mà cụm nội bộ vẫn thiếu GPU buộc đẩy lại ra đám mây, cấu hình gốc tính toàn bộ thời lượng trên đám mây cộng phụ phí, còn phép kiểm toán C3 đo thêm trường hợp cộng dồn cả đoạn 15 phút thăm dò ban đầu. Hình 3.1 tóm tắt toàn bộ quy trình bốn bước tích hợp và kết nối sang các mô-đun kiểm chứng.",
    )
    _add_figure(
        doc,
        "fig3_1_method_pipeline.png",
        "Hình 3.1: Kiến trúc tích hợp bốn bước đề xuất (đặc trưng nhân quả bằng min-heap, hồi quy bảo toàn đuôi CatBoost-Tweedie và hiệu chỉnh lũy thừa, quy tắc chọn việc đáng giữ chờ khóa từ tập kiểm định, lập lịch lai chọn lọc) kết nối với các mô-đun kiểm chứng mở rộng.",
    )

    _add_section(doc, "3.4. Thiết kế kiểm chứng chịu tải và các mô-đun mở rộng A–J")
    _add_para(
        doc,
        "Hiệu quả của quy tắc chờ phụ thuộc mạnh vào thông tin bộ lập lịch có khi nhận việc và các chi phí phát sinh khi đưa việc qua lại giữa cụm nội bộ và đám mây. Các mô-đun A–D lần lượt kiểm tra việc đo thử có chọn lọc, điều chỉnh hạn chờ theo phản hồi, kiểm toán dữ liệu và cách tính phí máy ảo. Các mô-đun E–I mở rộng phép thử sang chất lượng dự báo vùng đuôi, điều kiện thị trường đám mây, đường truyền dị thể, công bằng người dùng và quá tải hạ tầng. Mô-đun J đặt thêm câu hỏi về thời điểm chuyển việc: khi cụm nội bộ vừa có GPU trống, hệ thống nên cân nhắc đưa công việc nào đang chạy trên đám mây về?",
    )
    _add_para(
        doc,
        "Trước khi vào từng mô-đun, thí nghiệm chịu tải cơ sở của Khoảng trống 2 thử thách các bộ lập lịch trên đồng thời hai trục: tỷ lệ công việc không hỗ trợ tạm dừng p_nonpreempt thuộc {0%; 25%; 50%; 75%; 100%} và ba cấp phụ phí thời gian đưa việc về tỷ lệ với số GPU Delta_ovh(j) = gốc + phụ_trội × GPUs_j — mức lý tưởng (0 phút), mức vừa (2 phút + 1 phút/GPU = 10 phút cho đơn 8 GPU) và mức nặng (5 phút + 2 phút/GPU = 21 phút cho đơn 8 GPU), quy đổi thành chi phí c_j · Delta_ovh(j)/60 trên các cụm 48, 64 và 80 nút. Toàn bộ mười mô-đun mở rộng (A–J) dùng chung một động cơ mô phỏng thống nhất (cân bằng làm nóng đối xứng ở hai đầu và hạch toán đủ đoạn 15 phút đầu khi tràn lại lần hai, mốc JCT trung bình No-Wait trên Helios 64 nút là 2,818081 giờ; đối chiếu trọng số CPU trên động cơ gốc giữ mốc 2,818768 giờ):",
    )
    _add_bullet(doc, "Mô-đun A (Mô phỏng đo thử một epoch chọn lọc cho nhóm việc nặng nhất): ", "Trả lời câu hỏi “đo thử việc nào thì đáng tiền?” Chỉ những việc vượt ngưỡng chi phí tốp q% của CatBoost-Tweedie (khóa từ tập kiểm định, lọc chặt các việc kết thúc trước mốc cắt kiểm tra) mới được mô phỏng đo thử nhân quả thời lượng p_dur = min(thời_lượng_đo_tối_đa, t_j) ngoài hàng đợi chính, nhận tín hiệu t_j + N(0, (e · t_j)^2) (e = 13%, dưới giả định nền tảng đọc được tiến độ chạy thử) và trừ thẳng 100% tiền điện toán của phép đo vào tiết kiệm ròng.")
    _add_bullet(doc, "Mô-đun B (Bộ điều khiển thích nghi trực tuyến PI bám ngân sách JCT): ", "Trả lời câu hỏi “khi nào phản hồi theo kết quả vừa quan sát đến quá muộn?” Cập nhật liên tục hệ số chờ α_t theo cửa sổ trượt 150 công việc đã hoàn tất nhân quả để bám sát mục tiêu tăng JCT +2% hoặc +5%.")
    _add_bullet(doc, "Mô-đun C (Năm phép kiểm toán chặt chẽ C1–C5): ", "Trả lời câu hỏi “kết luận nào đổi khi siết quy ước hạch toán hoặc tính cả việc lỗi, bị hủy?” Lần lượt kiểm định thêm trọng số CPU vào Resource-Wait (C1), loại công việc kiểm định tràn sang khoảng kiểm tra (C2), hạch toán đủ đoạn 15 phút đầu khi tràn lần hai (C3), lặp năm hạt giống không tạm dừng và phụ phí GPU trên Philly (C4), và đánh giá trên dữ liệu thô gồm toàn bộ đơn lỗi/hủy (C5).")
    _add_bullet(doc, "Mô-đun D (Thuê máy ảo rời rạc và thời gian khởi động đám mây): ", "Trả lời câu hỏi “thuê nguyên gói máy và chờ khởi động làm đổi hóa đơn thế nào?” Mô phỏng làm tròn số GPU theo bậc máy ảo thương mại (1, 2, 4, 8 GPU và bội số của 8) kèm thời gian khởi động có tính phí (2–5 phút) và phụ phí đưa việc về cụm nội bộ.")
    _add_bullet(doc, "Mô-đun E (Dự báo hai bước, đo phần cứng thật và thu hồi có tương quan): ", "Tách ba phép thử: (E1a) dự báo thời lượng qua hai bước (Two-Stage Hurdle — ước tính khả năng việc chạy >= 1 giờ rồi kết hợp hai hồi quy Tweedie cho nhóm ngắn và nhóm dài t_j >= 0,5 giờ, hiệu chỉnh nội bộ 80/20); (E1b) đo trực tiếp tốc độ ghi write+fsync trên ổ NVMe thật cùng độ dao động nhịp tính toán (step_CV) làm tham số cho kiểm tra nhiễu đuôi nặng Student-t (df = 3, 15% lỗi đo thử); và (E2) nhóm không tạm dừng có tương quan (đa GPU >= 4 hoặc đa nút, và 50% nhóm người dùng) kèm băng thông lưu trạng thái chia sẻ 10–40 Gbps (2 GB/GPU).")
    _add_bullet(doc, "Mô-đun F (Hạn mức đám mây, giá Spot biến động, nhà cung cấp thu hồi máy Spot và phí truyền ra): ", "Hạch toán đầy đủ cả đoạn thăm dò 15 phút đầu của Star-Wait qua hạn mức {512; 256; 128} GPU, giá Spot chu kỳ ngày đêm (±30% + đỉnh 2,5×), phí truyền dữ liệu ra ngoài egress $0,09/GB, xác suất nhà cung cấp thu hồi máy Spot 5%/giờ và biến thể điều chỉnh hạn chờ theo giá tức thời (Price-Aware Tweedie).")
    _add_bullet(doc, "Mô-đun G (Lập lịch có tính đến chênh lệch phần cứng và đường truyền giữa hai cụm): ", "Có thêm máy trên đám mây chưa chắc xong sớm hơn nếu GPU chạy chậm, liên nút trao đổi chậm hoặc dữ liệu phải chờ truyền qua đường mạng dùng chung. Gán hệ số tốc độ cụm đám mây kappa_j = kappa_gpu * (1 + delta_comm * (nodes_j - 1)) và dung lượng truyền tỷ lệ GPUs_j * t_j qua WAN 10–25 Gbps; đồng thời thiết kế Hetero-Aware Tweedie nhân quả chỉ dùng t_hat_j tại lúc nộp.")
    _add_bullet(doc, "Mô-đun H (Bảo vệ cam kết cho việc ưu tiên và giảm chênh lệch giữa người dùng): ", "Đánh giá phân vị đuôi P95/P99, chỉ số công bằng Jain, lạm phát P90 người dùng và tỷ lệ vi phạm cam kết SLA trên 20% tác vụ ưu tiên cao. SLA-Fair Tweedie áp giới hạn 1 phút cho ngân sách chờ mỗi lượt của việc ưu tiên và giới hạn nhân quả lạm phát người dùng ở 1,15 (lưu ý giới hạn 1 phút áp cho ngân sách chờ mỗi lượt, còn tỷ lệ vi phạm đo trên JCT hoàn thành).")
    _add_bullet(doc, "Mô-đun I (Bộ điều khiển PI có cơ chế siết hạn chờ sớm, trôi phân bố và lỗi hạ tầng): ", "Gồm ba phép thử riêng: (I1) Guardrail PI — giống như giảm tốc khi thấy hàng xe phía trước đã ùn, hệ thống nhìn tuổi hàng đợi hiện hữu và tải đến ước tính s_hat(t) để siết hạn chờ sớm trước khi số liệu hoàn thành phản ánh quá tải; (I2) cập nhật huấn luyện trượt nhân quả qua Q1–Q4; và (I3) lỗi nút Poisson (MTBF 12–24h, MTTR 1h), straggler 2× (5%–10%) cùng nhà cung cấp thu hồi máy Spot.")
    _add_bullet(doc, "Mô-đun J (Chuyển việc về khi cụm nội bộ có GPU trống — Pull-on-Free Migration): ", "Hình dung một việc đang chạy ở xưởng thuê bên ngoài được cân nhắc đưa về ngay khi xưởng nhà vừa có chỗ trống. Thay vì rút việc đang chạy trên đám mây về chờ thêm một lượt trong hàng đợi nội bộ như Star-Wait gốc, Pull-on-Free vận hành 100% nhân quả: giữ chờ ngắn lúc nộp theo dự báo Tweedie, rồi ngay khi cụm nội bộ giải phóng GPU trống, kéo việc hỗ trợ lưu trạng thái đang chạy trên đám mây (đã chạy >= 15 phút, vừa khít số GPU trống, ưu tiên phần chi phí còn lại ước tính từ t_hat_j lớn nhất) về chạy tiếp từ điểm lưu trạng thái (checkpoint-resume). Hóa đơn đám mây vẫn tính đủ thời gian đã chạy, khởi động máy ảo và phụ phí đóng gói/chuyển dữ liệu, còn cụm nội bộ chạy tiếp phần còn lại cộng phụ phí khôi phục; đồng thời tách bạch rõ giả định checkpoint-resume này với cơ chế thăm dò rồi chạy lại của Star-Wait gốc.")
    _add_para(
        doc,
        "Xuyên suốt Chương 4, mọi kết quả đều gọi rõ ba cách đọc: (i) biên nội suy ước lượng mức tiết kiệm tốt nhất từ lượt quét tại một trần JCT cho trước; (ii) điểm lưới là cấu hình đã chạy thực tế và nằm dưới trần; và (iii) cấu hình đã khóa dùng tham số chọn trên tập kiểm định rồi báo đồng thời mức tiết kiệm và phần trăm tăng JCT thực đo trên tập kiểm tra. Số liệu đo trên thiết bị thật (step_CV, băng thông NVMe) luôn được tách bạch khỏi kết quả mô phỏng dựa trên nhật ký vận hành.",
    )

    # CHUONG 4
    _add_chapter(doc, "Chương 4. Kết quả và thảo luận")
    _add_section(doc, "4.1. Phạm vi thí nghiệm và quy ước đối chiếu")
    _add_para(
        doc,
        "Một điểm trên biên nội suy và một cấu hình đã khóa trả lời hai câu hỏi khác nhau: có thể đạt mức tiết kiệm nào qua cả lượt quét, và đạt được bao nhiêu khi đã chọn tham số từ trước? Chương này trình bày kết quả thực nghiệm giải mã Khoảng trống 1, Khoảng trống 2 và mười mô-đun mở rộng (A–J) trên hai tập dữ liệu cụm GPU thực tế: Helios Venus sạch (65.912 công việc, cụm chuẩn 64 nút / 512 GPU, s = 0,911), Microsoft Philly sạch (83.140 công việc, 36 nút / 288 GPU, s = 0,9125), cùng hai tập dữ liệu thô gồm đơn lỗi/hủy ở C5 (125.303 việc Helios trên 111 nút và 111.639 việc Philly trên 88 nút).",
    )
    _add_bullet(doc, "Biên nội suy: ", "Ước lượng mức tiết kiệm chi phí đám mây tốt nhất từ lượt quét tại đúng trần tăng thời gian từ lúc nộp đến lúc hoàn thành (JCT) cho trước (+2% hoặc +5%).", numbered=True)
    _add_bullet(doc, "Điểm lưới: ", "Cấu hình đã chạy thực tế và nằm dưới trần JCT mục tiêu, tránh sai khác do nội suy giữa hai điểm lưới thô.", numbered=True)
    _add_bullet(doc, "Cấu hình đã khóa: ", "Dùng tham số (α hoặc β) đã chốt trên tập kiểm định rồi báo đồng thời mức tiết kiệm và phần trăm tăng JCT thực đo trên tập kiểm tra.", numbered=True)

    _add_section(doc, "4.2. Giải mã hiệu ứng co biên độ đuôi và hiệu chỉnh lũy thừa")
    _add_para(
        doc,
        "Xếp hạng đúng các công việc dài vẫn có thể dẫn đến hạn chờ quá ngắn. Để thấy rõ vì sao “xếp hạng đúng 100% vẫn chưa đủ”, hãy xét hai công việc cùng số GPU: đơn A chạy 1 giờ và đơn B chạy 100 giờ (đơn B tốn tiền gấp 100 lần đơn A). Nếu bộ dự báo thực hiện phép lấy căn bậc hai t_hat tỷ lệ theo sqrt(t), thì thứ tự dài–ngắn hoàn toàn không đổi (ρ = 1,000), nhưng tỷ lệ thời gian giữ chờ giữa đơn B và đơn A bị ép từ 100:1 xuống còn 10:1. Vì bộ lập lịch không còn giữ đơn 100 giờ đủ lâu, phần lớn các đơn cực lớn bị đẩy sớm ra đám mây công cộng. Bảng 4.1 kiểm chứng trực tiếp cơ chế này trên tập kiểm tra Helios (64 nút) tại trần +5% JCT (biên nội suy).",
    )
    _add_uet_table(
        doc,
        ["Bộ dự báo", "MAE (phút)", "MedAE (phút)", "ρ_cost", "Tốp 10%", "Tỷ lệ t", "D10 TB (phút)", "+5% JCT"],
        [
            ["Kịch bản biết trước thật", "0,00", "0,00", "1,000", "97,6%", "1,000", "1.549,8", "82,06%"],
            ["Nhiễu Gaussian e=50%", "68,35", "1,36", "0,904", "94,9%", "1,003", "1.557,7", "73,60%"],
            ["Nhiễu Gaussian e=100%", "121,41", "2,53", "0,637", "80,8%", "1,099", "1.709,7", "48,93%"],
            ["Nhiễu nhân không chệch σ=1", "—", "—", "0,885", "96,7%", "0,910", "—", "77,54%"],
            ["Phép co căn bậc hai (t^0,5)", "—", "—", "0,961", "96,6%", "1,378", "—", "73,78%"],
            ["Phép co lũy thừa (t^0,3)", "—", "—", "0,912", "90,9%", "1,747", "—", "64,94%"],
            ["Phép co tuyến tính (0,25)", "—", "—", "0,842", "88,7%", "1,136", "—", "64,37%"],
            ["Trung vị lịch sử (không AI)", "153,63", "5,28", "0,661", "46,6%", "0,299", "286,3", "25,62%"],
            ["Trung bình lịch sử (không AI)", "211,87", "79,09", "0,637", "62,2%", "0,811", "380,5", "49,65%"],
            ["CatBoost-Log", "153,70", "3,60", "0,777", "77,5%", "0,152", "134,5", "40,52%"],
            ["CatBoost-Q80", "162,53", "10,01", "0,759", "73,4%", "0,698", "629,7", "44,71%"],
            ["CatBoost cộng phương sai log", "—", "—", "0,767", "79,4%", "0,646", "—", "45,22%"],
            ["CatBoost-Tweedie (p=1,5)", "184,87", "20,10", "0,725", "74,1%", "0,773", "521,4", "58,53%"],
            ["CatBoost-Tweedie lũy thừa (γ=1,6)", "—", "—", "0,723", "73,6%", "0,932", "—", "62,24%"],
        ],
        caption="Bảng 4.1: Chất lượng dự báo, khả năng bảo toàn vùng đuôi và mức tiết kiệm chi phí đám mây tại ngưỡng +5% JCT trên tập kiểm tra Helios (64 nút, s = 0,911). Chỉ số Tốp 10% là tỷ lệ chi phí mô hình hóa thật nằm trong nhóm 10% công việc được dự báo đắt nhất (mức lý tưởng là 97,60%); cột Tỷ lệ t là tỷ lệ tổng thời lượng dự báo trên tổng thời lượng thật ∑t_hat_j / ∑t_j; cột D10 TB là thời lượng dự báo trung bình của nhóm 10% công việc dài nhất.",
        font_pt=9.0,
        col_widths_cm=[3.8, 1.7, 1.8, 1.5, 1.6, 1.7, 2.0, 1.9],
    )
    _add_bullet(doc, "Sai số trung vị nhỏ hay xếp hạng tốt không đảm bảo tiết kiệm cao: ", "CatBoost-Log đạt sai số trung vị thấp nhất (3,60 phút) và tương quan xếp hạng theo chi phí cao nhất trong các mô hình thực tế (ρ_cost = 0,777, gom 77,5% tổng chi phí vào tốp 10%), nhưng chỉ tiết kiệm 40,52% — thấp hơn cả Resource-Wait vốn không dùng dự báo thời lượng (48,69%).")
    _add_bullet(doc, "Biên độ vùng đuôi mới quyết định hóa đơn: ", "Do tối ưu trên thang logarit, CatBoost-Log nén D10 TB từ 1.549,8 phút xuống 134,5 phút (Tỷ lệ t = 0,152; tỷ lệ tổng chi phí trọng số ∑c_j·t_hat_j / ∑c_j·t_j chỉ đạt 0,122). Ngược lại, CatBoost-Tweedie khôi phục D10 TB lên 521,4 phút (Tỷ lệ t = 0,773; tỷ lệ chi phí trọng số 1,107) đạt 58,53%, và bản hiệu chỉnh lũy thừa (γ = 1,6) đạt 62,24%.")
    _add_bullet(doc, "Thí nghiệm đối chứng xác nhận nguyên nhân nhân quả: ", "Ba phép co (t^0,5, t^0,3 và 0,25) giữ 100% thứ tự thời lượng (ρ = 1,000; ρ_cost lần lượt 0,961, 0,912 và 0,842) nhưng vẫn giảm từ 82,06% xuống 64,37%–73,78%. Trái lại, nhiễu nhân không chệch kỳ vọng (σ = 1, tương quan xếp hạng thời lượng chỉ 0,847) vẫn giữ 77,54% (94,5% mức biết trước thật).")
    _add_para(
        doc,
        "Hình 4.1 trực quan hóa sự khác biệt này. Trong ô bên trái, trục hoành biểu diễn thời lượng thật trung bình của mười nhóm phân vị tăng dần (tính bằng phút trên thang logarit, nên khoảng cách ngang giữa D1–D10 không đều nhau) và trục dọc biểu diễn thời lượng dự báo trung bình của từng nhóm (đường chéo y = x là dự báo lý tưởng không chệch). Ô bên phải đối chiếu trực tiếp mức tiết kiệm chi phí đám mây đạt được ở hai ngưỡng ngân sách +2% và +5% JCT.",
    )
    _add_figure(doc, "fig3_real_vs_a6_diagnostics.png", "Hình 4.1: Hiệu chuẩn theo mười nhóm phân vị thời lượng thật (phía trên) và mức tiết kiệm chi phí đám mây tương ứng ở ngưỡng +2% và +5% JCT (phía dưới) trên tập kiểm tra Helios (64 nút).", width_in=5.6)
    _add_para(
        doc,
        "Có thể đọc rõ từ Hình 4.1: ở đồ thị phía trên, hai mô hình nhiễu nhân tạo Gaussian của Phụ lục A.6 bám tương đối sát đường chéo từ D1 đến D9 (ở D10 của e = 100%, trung bình dự báo đạt 1.709,7 so với 1.549,8 phút thực tế, cao hơn khoảng +10,3% do cắt giá trị âm), còn CatBoost-Log và trung vị lịch sử gãy gập mạnh từ nhóm phân vị thứ tám và tụt sâu dưới đường chéo ở nhóm thứ mười. Nhờ giữ kỳ vọng có điều kiện tốt hơn ở nhóm nặng nhất, CatBoost-Tweedie tạo bước nhảy gần +18 điểm phần trăm trên biểu đồ cột phía dưới tại ngưỡng +5% JCT. Đáng chú ý, theo tiêu chí chọn mô hình trên tập kiểm định (trung bình hai mốc +3% và +5%), CatBoost-Q80 (40,18%; riêng tại +5% là 41,48%) từng nhỉnh hơn nhẹ so với CatBoost-Tweedie (39,22%; riêng tại +5% là 40,63%), nhưng khi sang tập kiểm tra thì phân vị 80% chững lại ở 44,71% còn Tweedie đạt 58,53% nhờ bám sát hơn ở vùng phân vị 95%–99%.",
    )
    _add_para(
        doc,
        "Hình 4.2 tiếp tục minh họa thí nghiệm kiểm chứng cơ chế co đuôi (ô (a)) và hiệu quả của hiệu chỉnh lũy thừa (ô (b)). Ở cả hai ô, trục ngang biểu diễn mức tăng JCT trung bình chấp nhận được (càng về bên trái người dùng đợi càng ít) và trục dọc là phần trăm chi phí đám mây tiết kiệm được so với No-Wait.",
    )
    _add_figure(doc, "fig5_gap1_mechanism_and_power.png", "Hình 4.2: Chứng minh cơ chế Khoảng trống 1 trên Helios (64 nút): (a) các phép co giữ nguyên thứ hạng thời lượng vẫn tụt xuống dưới đường nhiễu nhân không chệch; (b) hiệu chỉnh lũy thừa (γ = 1,6) nâng hiệu quả CatBoost-Tweedie tại +1% và +5% JCT.", width_in=5.6)
    _add_para(
        doc,
        "Trên Hình 4.2(a), đường nhiễu nhân không chệch (σ = 1) nằm sát ngay dưới đường biết trước thật, còn toàn bộ các đường phép co dù bảo toàn tuyệt đối thứ tự thời lượng đều rớt xuống thấp hơn rõ rệt — chứng tỏ thứ hạng thời lượng hoàn hảo vẫn chưa đủ để bảo toàn hiệu quả lập lịch. Ở Hình 4.2(b), phép hiệu chỉnh lũy thừa với số mũ γ = 1,6 chốt từ tập kiểm định đưa mức tiết kiệm tại ngưỡng chặt +1% JCT lên 35,99% (+7,6 điểm phần trăm) và tại +5% JCT lên 62,24% (+3,7 điểm phần trăm, khôi phục 75,8% mức biết trước thật với 0 lần thu hồi; riêng tại ngưỡng +2% JCT giảm nhẹ còn 42,32% so với 44,06%). Hệ số mũ lũy thừa này phụ thuộc vào độ lệch của phân phối thời lượng trên từng cụm nên cần được chọn lại trên tập kiểm định khi chuyển sang hạ tầng mới.",
    )

    _add_section(doc, "4.3. Biên Pareto, quét tải cụm và độ nhạy chi phí thu hồi trên Helios")
    _add_para(
        doc,
        "Bảng 4.2 đối chiếu toàn bộ 14 chính sách lập lịch trên 11.184 công việc chấm điểm của tập kiểm tra Helios (64 nút) qua sáu mốc ngân sách từ +1% đến +10% JCT (hai mốc +8% và +10% được gộp chung ở cột cuối). Để đọc nhanh biên đánh đổi, với mỗi cột mốc JCT, giá trị lớn hơn cho thấy chính sách tiết kiệm được nhiều chi phí đám mây hơn ở cùng độ trễ trung bình chấp nhận được.",
    )
    _add_uet_table(
        doc,
        ["Chính sách", "Thu hồi", "+1% JCT", "+2% JCT", "+3% JCT", "+5% JCT", "+8% / +10%"],
        [
            ["Compute-Wait thật (100%)", "Không", "53,51%", "58,65%", "68,64%", "82,06%", "91,52% / 93,73%"],
            ["Gaussian e=50% (App. A.6)", "Không", "39,29%", "51,82%", "60,56%", "73,60%", "80,69% / 82,99%"],
            ["Gaussian e=100% (App. A.6)", "Không", "26,73%", "39,85%", "40,33%", "48,93%", "48,93% / 48,93%"],
            ["Star-Wait gốc (No-TE)", "Có", "27,77%", "44,12%", "52,07%", "66,26%", "76,22% / 82,83%"],
            ["Lai Star-Wait + Tweedie", "Có (ít)", "39,12%", "44,95%", "46,74%", "63,93%", "78,07% / 83,39%"],
            ["Lai Star-Wait + Q80", "Có (ít)", "14,97%", "35,70%", "41,16%", "59,65%", "67,06% / 72,11%"],
            ["Lai Star-Wait + TB lịch sử", "Có (ít)", "18,58%", "32,41%", "40,29%", "45,45%", "54,08% / 59,25%"],
            ["CatBoost-Tweedie", "Không", "28,38%", "44,06%", "50,62%", "58,53%", "69,97% / 78,76%"],
            ["CatBoost-Q80", "Không", "15,37%", "31,91%", "36,94%", "44,71%", "57,09% / 64,25%"],
            ["CatBoost-Log", "Không", "20,84%", "25,80%", "33,00%", "40,52%", "56,46% / 61,79%"],
            ["Trung bình lịch sử (không AI)", "Không", "22,33%", "25,50%", "38,58%", "49,65%", "53,94% / 61,04%"],
            ["Trung vị lịch sử (không AI)", "Không", "10,94%", "14,52%", "20,72%", "25,62%", "36,24% / 44,02%"],
            ["Resource-Wait (No-TE)", "Không", "23,99%", "35,95%", "46,18%", "48,69%", "59,00% / 64,01%"],
            ["Constant-Wait", "Không", "3,29%", "3,29%", "5,79%", "10,95%", "13,24% / 14,97%"],
        ],
        caption="Bảng 4.2: Phần trăm tiết kiệm chi phí đám mây trên đường biên Pareto từ +1% đến +10% JCT tại Helios tập kiểm tra (64 nút). Nhóm trên là đường tham chiếu giả định; nhóm giữa dùng thu hồi; nhóm dưới không dùng thu hồi.",
        font_pt=9.5,
        col_widths_cm=[4.2, 1.6, 1.8, 1.8, 1.8, 1.8, 3.0],
    )
    _add_para(
        doc,
        "Bốn nhận định nổi bật được rút ra từ Bảng 4.2. Thứ nhất, các quy tắc đơn giản không nhìn thời lượng công việc đều bị giới hạn rất thấp: Constant-Wait chỉ giảm 3,29% ở +1%/+2% JCT và 10,95% ở +5% JCT, còn Resource-Wait (cấu hình chuẩn chỉ tính GPU) dừng ở 35,95% và 48,69%. Thứ hai, trong nhóm hoàn toàn không thu hồi công việc, CatBoost-Tweedie dẫn đầu toàn bộ dải ngân sách từ +1% đến +10% (28,38% tới 78,76%), vượt CatBoost-Log tới +18,26 điểm phần trăm tại +2% JCT (44,06% so với 25,80%) và +18,01 điểm phần trăm tại +5% JCT (58,53% so với 40,52%), thậm chí gần như ngang ngửa Star-Wait ngay tại +2% JCT (44,06% so với 44,12%). Thứ ba, cơ chế lai kết hợp Tweedie vượt Star-Wait gốc ở cả vùng ngân sách chặt +1%/+2% JCT (39,12% và 44,95% so với 27,77% và 44,12%) lẫn vùng mở rộng +8%/+10% (78,07% / 83,39%); tại +5% Pareto nội suy, phương pháp lai kém nhẹ 2,33 điểm phần trăm (63,93% so với 66,26%), còn khi xét đúng các điểm lưới thực đo nằm dưới trần +5%, hai chính sách tiết kiệm tương đương nhau (62,12% ở +4,714% JCT với 423 lần thu hồi so với 62,09% ở +3,938% JCT với 530 lần thu hồi, giảm 20,2%; điểm 579 lần thu hồi của Star-Wait nằm tại mức +5,096% vượt nhẹ trần). Thứ tư, giữa mức tốt nhất hiện tại (58,53%–66,26%) và kịch bản biết trước thật (82,06%) vẫn còn khoảng trống 16–23 điểm phần trăm thuộc về những công việc lớn ít xuất hiện tiền sử tương tự, mở đường trực tiếp cho thí nghiệm mô phỏng đo thử chọn lọc ở Mục 4.6.",
    )
    _add_para(
        doc,
        "Hình 4.3 biểu diễn trực quan toàn bộ các đường biên trên. Khi đọc đồ thị này, hãy đặt một đường thẳng đứng tại hoành độ mục tiêu (chẳng hạn x = +5% JCT): trên mỗi 100 đơn vị chi phí đám mây của No-Wait, Resource-Wait cắt ở 48,69% (tức còn tốn 51,31 đơn vị) còn CatBoost-Tweedie cắt ở 58,53% (còn tốn 41,47 đơn vị), tiết kiệm thêm 9,84 đơn vị chi phí ở cùng độ trễ trung bình.",
    )
    _add_figure(doc, "fig1_pareto_64nodes.png", "Hình 4.3: Đường biên đánh đổi Pareto giữa phần trăm tăng JCT trung bình (trục ngang) và phần trăm giảm chi phí đám mây (trục dọc) trên tập kiểm tra Helios (64 nút, 11.184 công việc chấm điểm).")
    _add_para(
        doc,
        "Trên Hình 4.3, các đường cong tách thành ba tầng rõ rệt: tầng cao nhất là các mốc tham chiếu lý tưởng; tầng giữa gồm Star-Wait, cơ chế lai và CatBoost-Tweedie bám sát nhau từ +2% JCT trở đi; và tầng dưới cùng gồm CatBoost-Log, trung vị lịch sử và Constant-Wait. Tuy vậy, biên Pareto này chưa phản ánh trường hợp thay đổi tải cụm và chi phí thu hồi khác không; hai yếu tố này được kiểm tra tiếp ở Hình 4.4 và Hình 4.5.",
    )
    _add_para(
        doc,
        "Để kiểm tra khả năng giữ vững hiệu quả khi quy mô cụm thay đổi, toàn bộ siêu tham số đóng băng tại mức 64 nút được giữ nguyên và quét qua chín kích thước cụm (32, 40, 48, 56, 64, 72, 80, 96 và 112 nút) như trên Hình 4.4. Ba ô của hình lần lượt cho biết phần trăm tiết kiệm chi phí đám mây, độ tăng JCT thực đo và tỷ lệ sử dụng GPU của cụm nội bộ theo số nút cụm (tại 112 nút với s = 0,520, chi phí đám mây của No-Wait bằng 0 nên tỷ lệ tiết kiệm tương đối không xác định và được bỏ trống trên đồ thị).",
    )
    _add_figure(doc, "fig2_load_sweep.png", "Hình 4.4: Quét theo chín kích thước cụm từ 32 đến 112 nút trên Helios tập kiểm tra với tham số đóng băng từ 64 nút: (a) phần trăm tiết kiệm chi phí; (b) độ tăng JCT thực đo; (c) mức độ tận dụng GPU cụm nội bộ.")
    _add_para(
        doc,
        "Hình 4.4 cho thấy sự phân chia ba vùng tải rất rõ ràng. Ở vùng quá tải 32–48 nút (tại 48 nút có s = 1,214), việc đẩy lên đám mây rồi thu hồi liên tục làm Star-Wait phải thu hồi tới 1.024 lần và tụt xuống dưới CatBoost-Tweedie (26,0% so với 30,9%); ở vùng tải vừa 64–80 nút (như tại 72 nút với s = 0,810), cơ chế lai với Tweedie tận dụng khe trống cụm nhà để đạt 71,8% so với 64,3%; còn tại 112 nút (s = 0,520), cụm nội bộ dư tải tới mức ngay cả No-Wait cũng không cần đẩy công việc lên đám mây. Hình 4.5 xét thêm tác động của phụ trội cố định từ 0 đến 15 phút cho mỗi lần thu hồi tại +2% JCT (ô (a)) và +5% JCT (ô (b)).",
    )
    _add_figure(doc, "fig4_preemption_sensitivity.png", "Hình 4.5: Độ nhạy khi cộng thêm phụ trội thời gian và chi phí cố định từ 0 đến 15 phút cho mỗi lần thu hồi tại ngưỡng +2% JCT (a) và +5% JCT (b) trên Helios (64 nút).", width_in=5.5)
    _add_para(
        doc,
        "Trên Hình 4.5, đường biểu diễn của CatBoost-Tweedie hoàn toàn nằm ngang (44,06% ở +2% JCT) vì không thực hiện thu hồi, trong khi Star-Wait có xu hướng giảm chung từ 44,12% xuống 41,06% ở mốc 5 phút, nhích nhẹ lên 42,66% ở mốc 10 phút rồi rơi xuống 39,15% khi phụ trội đạt 15 phút, còn cơ chế lai giữ mức 44,95%, 43,37%, 44,63% và 41,94%. Ngay khi chi phí mỗi lần thu hồi đạt mức 5 phút trở lên tại ngưỡng chặt +2% JCT, phương pháp không thu hồi đã vượt lên trên Star-Wait tới +4,9 điểm phần trăm ở mốc 15 phút.",
    )

    _add_section(doc, "4.4. Kiểm chứng chéo trên cụm Microsoft Philly")
    _add_para(
        doc,
        "Để kiểm tra xem các kết quả trên có phụ thuộc vào đặc thù riêng của cụm Helios hay không, toàn bộ quy trình được chạy độc lập trên bộ dữ liệu thứ hai là Microsoft Philly [2] gồm 83.140 công việc hoàn thành (36 nút, mức tải s = 0,9125; theo quy ước phát lại của bộ mô phỏng, cấu hình GPU được lấy theo lần chạy thành công cuối cùng và đặt số CPU bằng 0, trong khi kiểm tra ngẫu nhiên 100 công việc xác nhận 100% đặc trưng lịch sử không rò rỉ tương lai). Bảng 4.3 trình bày chi tiết mức tiết kiệm chi phí ở các ngưỡng JCT cùng tỷ lệ bảo toàn so với quy tắc Compute-Wait biết trước thời lượng thật.",
    )
    _add_uet_table(
        doc,
        ["Chính sách", "+1% JCT", "+2% JCT", "+5% JCT", "+10% JCT", "% so với thật (+2%/+5%)"],
        [
            ["Compute-Wait thật", "11,76%", "15,81%", "27,65%", "33,70%", "100,0% / 100,0%"],
            ["Gaussian e=100% (App. A.6)", "13,84%", "17,93%", "24,38%", "31,82%", "113,4% / 88,2%"],
            ["Gaussian e=50% (App. A.6)", "9,74%", "15,17%", "23,65%", "33,35%", "95,9% / 85,5%"],
            ["CatBoost-Tweedie (p=1,7)", "8,65%", "12,76%", "20,17%", "25,38%", "80,7% / 72,9%"],
            ["Trung vị lịch sử (không AI)", "9,01%", "12,49%", "19,26%", "25,96%", "79,0% / 69,6%"],
            ["CatBoost-Log", "8,73%", "12,05%", "18,98%", "22,26%", "76,2% / 68,6%"],
            ["Trung bình lịch sử (m=3)", "9,17%", "11,62%", "18,26%", "25,30%", "73,5% / 66,0%"],
            ["CatBoost-Q80", "7,42%", "10,86%", "17,71%", "24,11%", "68,7% / 64,0%"],
            ["Lai chọn lọc + TB lịch sử", "4,01%", "8,72%", "17,57%", "23,35%", "55,1% / 63,6%"],
            ["CatBoost-Log lũy thừa (γ=2,0)", "7,62%", "11,50%", "17,52%", "24,31%", "72,7% / 63,4%"],
            ["Lai chọn lọc + Tweedie", "3,60%", "7,68%", "17,45%", "24,75%", "48,6% / 63,1%"],
            ["Star-Wait gốc (No-TE)", "3,70%", "6,16%", "14,86%", "19,43%", "39,0% / 53,7%"],
            ["Resource-Wait (No-TE)", "5,09%", "6,82%", "11,81%", "18,20%", "43,2% / 42,7%"],
        ],
        caption="Bảng 4.3: Kết quả kiểm chứng chéo trên tập kiểm tra Microsoft Philly (36 nút, s = 0,9125). Cột cuối biểu thị tỷ lệ phần trăm hiệu quả giữ được so với quy tắc Compute-Wait dùng thời lượng thật tại hai ngưỡng +2% và +5% JCT.",
        font_pt=9.5,
    )
    _add_para(
        doc,
        "Số liệu từ Bảng 4.3 xác nhận ba điểm quan trọng. Thứ nhất, CatBoost-Tweedie (p = 1,7) tiếp tục dẫn đầu mọi phương pháp dự báo thực tế ở +2% và +5% JCT (12,76% và 20,17%), bảo toàn được 80,7% và 72,9% mức của Compute-Wait thật (rất khớp với tỷ lệ 75,1% và 71,3% trên Helios) và vượt qua cả Star-Wait (+5,31 điểm phần trăm tại +5% JCT) lẫn Resource-Wait (+8,36 điểm phần trăm) ngay cả khi chưa tính phụ trội thu hồi. Thứ hai, việc nhiễu Gaussian e = 100% đạt tới 113,4% mức tham chiếu tuyến tính tại +2% JCT nhắc nhở rằng Compute-Wait thật chỉ là một quy tắc tỷ lệ tuyến tính chứ không phải giới hạn tối ưu toàn cục. Thứ ba, do trung vị thời lượng thật của Philly là 9,50 phút (gấp đôi mức 4,42 phút của Helios; trung bình nhóm 10% dài nhất đạt 2.081,6 phút) nên trung vị lịch sử đỡ bị co hơn (19,26%), còn CatBoost-Log vẫn co về 148,5 phút so với 733,7 phút của Tweedie; đồng thời tỷ lệ công việc nhiều GPU lớn trên Philly làm Star-Wait tốn chi phí đáng kể ngay trong 15 phút thăm dò ban đầu trên đám mây.",
    )
    _add_para(
        doc,
        "Hình 4.6 tóm tắt đường biên Pareto trên Microsoft Philly ở ô (a) và đối chiếu tỷ lệ bảo toàn hiệu quả tại +5% JCT giữa hai cụm ở ô (b).",
    )
    _add_figure(doc, "fig6_philly_cross_trace.png", "Hình 4.6: Kiểm chứng chéo trên Microsoft Philly (36 nút, s = 0,9125): (a) đường biên đánh đổi chi phí – JCT; (b) tỷ lệ giữ mức hiệu quả của Compute-Wait thật tại +5% JCT giữa cụm Helios và Philly.")
    _add_para(
        doc,
        "Nhìn vào Hình 4.6(b), cột hiệu quả của CatBoost-Tweedie duy trì ổn định trên ngưỡng 71% qua cả hai cụm độc lập dù cấu trúc công việc hoàn toàn khác nhau, trong khi Star-Wait dao động mạnh từ 80,7% trên Helios (khi phụ trội bằng 0) rơi xuống chỉ còn 53,7% trên Philly.",
    )

    _add_section(doc, "4.5. Cơ chế lai chọn lọc và độ bền dưới thu hồi thực tế")

    _add_para(
        doc,
        "Khi đưa tỷ lệ công việc không hỗ trợ tạm dừng tăng dần từ 0% lên 100% ở ngưỡng +2% JCT, Star-Wait rơi từ 44,12% (ở 0%) xuống 35,21% (ở 25%) và 23,71% (ở 50% ở đợt chạy cơ sở 1 hạt giống; đạt 15,28 ± 13,28% trên 3/5 hạt giống nội suy được ở đợt C4); tới mốc 75%, Star-Wait không còn điểm nội suy Pareto tại đúng +2% JCT (0/5 hạt giống; điểm lưới dưới trần trung bình còn 9,84%) và chỉ rơi về đúng 0,00% tại mốc 100% (lượt chạy đơn định). Ngược lại, cơ chế lai chọn lọc với Tweedie vẫn giữ ổn định mức tiết kiệm 43,4%–44,8% qua năm hạt giống ở vùng 25%–75% (đạt 46,40% ở 0%, 45,31 ± 1,78% qua 3 hạt giống đợt cơ sở và 43,42 ± 4,89% đủ 5/5 hạt giống đợt C4 tại mốc 50%, cùng 45,88% và 65,22% tại mốc 100%), còn thuần CatBoost-Tweedie bất biến hoàn toàn ở 44,06% và 58,53%.",
    )
    _add_para(
        doc,
        "Với kịch bản phụ trội thu hồi tăng tỷ lệ theo số GPU ở mức nặng (5 phút cộng 2 phút cho mỗi GPU), một công việc 8 GPU chạy tới phút thứ 15 trên đám mây rồi bị thu hồi sẽ phát sinh tổng cộng 15 + (5 + 2 × 8) = 36 phút tiền thuê đám mây trong khi mới xử lý được 15 phút công việc thật. Hình 4.7 tổng hợp trọn vẹn tác động của cổng lọc chi phí ở ô (a), vách đá sụp đổ theo tỷ lệ công việc không tạm dừng được ở ô (b) và sự suy giảm theo kích thước cụm dưới phụ trội tỷ lệ GPU ở ô (c).",
    )
    _add_figure(doc, "fig7_gap2_realistic_preemption.png", "Hình 4.7: Giải quyết Khoảng trống 2 trên Helios Venus: (a) cổng lọc chi phí tốp 10%; (b) độ bền qua tỷ lệ công việc không tạm dừng được 0%–100% (Star-Wait mất điểm nội suy biên Pareto +2% từ mốc 75%; điểm lưới thực đo dưới trần còn 9,84% ở 75% và về 0% ở 100%); (c) suy giảm hiệu quả khi phụ trội tăng theo số GPU qua 48, 64 và 80 nút.")
    _add_para(
        doc,
        "Ba khung hình của Hình 4.7 minh họa rõ ba kết luận thực tế. Ở ô (c), tại cụm quá tải 48 nút với phụ trội nặng, Star-Wait tụt xuống 0,00% ở +2% JCT và 4,53% ở +5% JCT, trong khi CatBoost-Tweedie không dùng thu hồi vẫn giữ vững 13,44% và 20,83% (gấp 4,6 lần tại +5%); tại 64 nút, CatBoost-Tweedie giữ 42,58% và 57,04% so với 25,29% và 43,31% (+17,29 và +13,73 điểm phần trăm); và tại 80 nút ở +2% JCT, cơ chế lai chọn lọc đạt 91,62% so với 81,79%.",
    )

    _add_section(doc, "4.6. Kết quả các mô-đun mở rộng")
    _add_subsection(doc, "4.6.1. Mô phỏng đo thử một epoch chọn lọc cho nhóm công việc nặng nhất (Mô-đun A)")
    _add_para(
        doc,
        "Ý tưởng của Mô-đun A giống như cơ chế khám sàng lọc có chọn lọc tại phòng khám: chỉ những đơn hàng có dấu hiệu nằm trong nhóm tốn kém nhất theo dự báo ban đầu mới được mô phỏng đo thử một bước chạy ngắn ngoài hàng đợi (tín hiệu nhiễu phát hành từ t_j + N(0, (e · t_j)^2) dưới giả định nền tảng đọc được tiến độ chạy thử) trước khi xếp lịch, đồng thời khấu trừ thẳng 100% chi phí phép đo vào mức tiết kiệm ròng cuối cùng. Bảng 4.4 tổng hợp kết quả trên hai cụm Helios (64 nút) và Philly (36 nút).",
    )
    _add_uet_table(
        doc,
        ["Cấu hình cổng đo thử", "Tỷ lệ đo", "Phí đo", "Ròng +2%", "Đóng băng +2%", "Ròng +5%", "Đóng băng +5%"],
        [
            ["Helios Venus (64 nút, tải s = 0,911):", "", "", "", "", "", ""],
            ["Không đo thử", "0,00%", "0,00%", "44,06%", "27,79% (+0,97%)", "58,53%", "43,62% (+1,87%)"],
            ["Cổng VIP 10% (1m, e=13%)", "9,75%", "1,38%", "58,24%", "43,45% (+0,59%)", "75,03%", "52,91% (+1,10%)"],
            ["Cổng VIP 10% (2m, e=13%)", "9,75%", "2,13%", "58,30%", "41,93% (+0,60%)", "74,41%", "49,04% (+1,09%)"],
            ["Đo 100% gốc (2m, e=13%)", "100,00%", "4,48%", "57,33%", "44,78% (+0,66%)", "78,63%", "52,98% (+1,39%)"],
            ["Cổng VIP 10% (5m, e=13%)", "9,75%", "3,63%", "53,29%", "40,61% (+0,61%)", "72,10%", "48,15% (+1,26%)"],
            ["Cổng VIP 20% (5m, e=13%)", "16,98%", "4,95%", "55,84%", "44,13% (+0,63%)", "71,93%", "51,07% (+1,31%)"],
            ["Đo 100% gốc (5m, e=13%)", "100,00%", "8,29%", "54,03%", "43,38% (+0,62%)", "77,40%", "48,44% (+1,37%)"],
            ["Microsoft Philly (36 nút, tải s = 0,9125):", "", "", "", "", "", ""],
            ["Không đo thử", "0,00%", "0,00%", "13,62%", "15,26% (+2,35%)", "20,03%", "20,94% (+5,27%)"],
            ["Cổng VIP 10% (1m / 2m)", "14,96%", "0,18–0,36%", "17,24% / 16,15%", "15,16% (+1,45%) /\n13,44% (+1,44%)", "26,06% / 26,92%", "25,27% (+4,35%) /\n26,10% (+4,28%)"],
            ["Đo 100% gốc (1m / 2m)", "100,00%", "0,42–0,75%", "15,62% / 16,07%", "13,04% (+1,48%) /\n14,37% (+1,46%)", "26,16% / 25,52%", "25,34% (+4,48%) /\n25,07% (+4,55%)"],
        ],
        caption="Bảng 4.4: Mô-đun A: Tiết kiệm chi phí đám mây ròng (đã trừ 100% chi phí đo thử, đánh giá dưới giả định có tín hiệu đo) giữa không đo thử, đo thử chọn lọc qua cổng VIP theo ngưỡng tập kiểm định và đo toàn bộ 100% công việc trên Helios (64 nút) và Philly (36 nút).",
        font_pt=8.8,
        col_widths_cm=[3.4, 1.5, 1.6, 2.0, 2.75, 2.0, 2.75],
    )
    _add_para(
        doc,
        "Số liệu ở Bảng 4.4 phân tách rõ ba thước đo: trên Helios với cổng VIP 10% (1 phút, e = 13%), bằng việc đo thử 9,75% công việc (phí đo 1,38%), tiết kiệm ròng theo biên Pareto nội suy nhảy vọt từ 44,06% lên 58,24% tại +2% JCT và từ 58,53% lên 75,03% tại +5% JCT (ổn định 74,36%–75,03% qua ba hạt giống; giữ 75,44% khi e = 25%); theo điểm lưới thực đo dưới trần đạt 52,91% (tại +1,10% JCT) và 74,12% (tại +4,67% JCT); còn khi đóng băng tham số từ kiểm định đạt 43,45% (ở +0,59% JCT) và 52,91% (ở +1,10% JCT). Đáng chú ý, tại ngưỡng Pareto +2% JCT, khi chi phí đo tăng lên 2 phút hoặc 5 phút, phương án đo 100% đốt oan 4,48%–8,29% chi phí cho 90% công việc nhỏ, khiến cổng lọc VIP tốp 10% (58,30% ở 2 phút) và tốp 20% (55,84% ở 5 phút) vượt qua đo 100% (57,33% và 54,03%); trái lại, tại ngưỡng Pareto +5% JCT, đo 100% đạt cao hơn ở 2 phút và 5 phút (78,63% và 77,40% so với 74,41% và 71,93%), còn ở bước đo 1 phút thì VIP tốp 20% (78,06% tại +5% và 61,24% tại +2%) đạt ngang hoặc nhỉnh hơn nhẹ đo 100% (77,97%). Đường chuẩn 0m (không phí đo, 77,58% tại VIP 20%) nằm thấp hơn đường 1 phút một chút (0,48 điểm phần trăm) chỉ do sai số lấy mẫu ngẫu nhiên khi nội suy biên. Trên Philly, cổng lọc VIP tốp 10% đạt 26,92% so với 25,52% ở mức đo 2 phút (+5% Pareto). Hình 4.8 biểu diễn sự biến thiên tiết kiệm ròng theo các phân vị danh nghĩa của cổng lọc VIP.",
    )
    _add_figure(doc, "fig8_micro_profiling.png", "Hình 4.8: Mô-đun A: Tiết kiệm chi phí ròng (đã trừ 100% chi phí đo thử) theo phân vị danh nghĩa của cổng lọc VIP (0%, 5%, 10%, 20%, tương ứng tỷ lệ đo thật 9,75% trên Helios và 14,96% trên Philly ở mốc 10%) tới đo 100% trên Helios (a) và Philly (b). Trên Helios (a), đường 0m (không phí đo) đạt 77,58% tại VIP 20% (lệch nhẹ 0,48 điểm % dưới đường 1m 78,06% do nhiễu lấy mẫu ngẫu nhiên).", width_in=5.6)
    _add_para(
        doc,
        "Trên Hình 4.8, cả hai cụm đều thể hiện rõ quy luật bão hòa nhanh: độ dốc tăng mạnh nhất nằm ngay trong đoạn từ 0% tới phân vị danh nghĩa 10% của cổng VIP, sau đó đường cong đi ngang hoặc quay đầu giảm xuống khi tiến tới đo toàn bộ 100% ở ngưỡng +2% với mức phí đo 2 phút và 5 phút. Tuy nhiên, kết quả này mô phỏng tín hiệu đo nhân tạo dưới giả định hệ thống đọc được bước chạy thử đại diện cho tốc độ toàn phần.",
    )

    _add_subsection(doc, "4.6.2. Bộ điều khiển trực tuyến PI bám ngân sách JCT (Mô-đun B)")
    _add_para(
        doc,
        "Nguyên lý của bộ điều khiển tỷ lệ – tích phân (PI) tương tự người trông bể nước chỉnh van dựa trên thời gian chảy đầy của nhóm 150 xô nước vừa hứng xong. Khi đóng băng tham số tĩnh từ 64 nút đưa sang cụm nhẹ tải 80 nút (s = 0,729), phương án tĩnh chỉ dùng hết 0,52% trong ngân sách +5% JCT nên bỏ lỡ tiềm năng tiết kiệm. Bộ điều khiển trực tuyến (k_p = 2,0, k_i = 0,25, cửa sổ 150 công việc) hiệu chỉnh trên tập kiểm định {48; 64; 80} nút tự động mở rộng hệ số α_t bám sát ngưỡng +4,90% JCT, nâng tiết kiệm ở 80 nút lên 84,51% (+13,79 điểm phần trăm so với 70,72%, bản lai đạt 89,19%) và triệt tiêu 100% hóa đơn tại 96 nút (Bảng 4.5).",
    )
    _add_uet_table(
        doc,
        ["Kịch bản tải Helios", "Tĩnh (Tw.)", "PI Tweedie", "PI Lai", "Nhận xét bám trần (+5%)"],
        [
            ["64 nút (s=0,911, vừa)", "43,62% (+1,87)", "31,90% (+2,49)", "48,85% (+4,57)", "Bản lai bám sát trần"],
            ["80 nút (s=0,729, nhẹ)", "70,72% (+0,52)", "84,51% (+4,90)", "89,19% (+2,30)", "Tăng thêm +13,79 điểm %"],
            ["96 nút (s=0,607, dư)", "91,01% (+0,09)", "100,0% (+0,19)", "99,69% (+0,12)", "Triệt tiêu 100% hóa đơn"],
            ["48 nút (s=1,214, căng)", "25,19% (+5,96)", "20,31% (+5,93)", "23,88% (+8,32)", "PI Tw. +0,93 đ%; Lai +3,32 đ%"],
            ["Tải thay đổi theo giờ (64n)", "28,00% (+3,62)", "20,59% (+2,12)", "26,60% (+9,67)", "Tĩnh tốt hơn PI tại 64n"],
            ["32–40 nút (quá tải nặng)", "11,2–14,4%", "1,2–11,7% (+18,7/+14,4)", "8,2–8,0% (+17,0/+11,4)", "JCT tăng +11,4–18,7% (vượt trần)"],
        ],
        caption="Bảng 4.5: Mô-đun B: Đối chiếu bộ điều khiển trực tuyến PI (mục tiêu +5% JCT) với phương án đóng băng tham số tĩnh từ cụm 64 nút trên Helios Venus. Kịch bản tải thay đổi theo thời gian kiểm tra khả năng điều chỉnh của bộ điều khiển trên cùng luồng dự báo cố định.",
        font_pt=9.0,
        col_widths_cm=[3.8, 2.7, 3.1, 3.1, 3.3],
    )
    _add_para(
        doc,
        "Tuy nhiên, Bảng 4.5 và Hình 4.9 cũng ghi nhận hai giới hạn rõ rệt. Thứ nhất, ở vùng quá tải nặng 32–40 nút (s = 1,46–1,82) hoặc chuỗi tắc kéo dài trên Philly (nơi bản lai vượt trần từ +4,02 đến +43,31 điểm phần trăm), bộ điều khiển phản hồi muộn dẫn đến vượt ngưỡng JCT (với mục tiêu +5%, độ tăng JCT thực đo của PI Tweedie vọt lên +18,71%/+14,41%, tức vượt trần +13,71/+9,41 điểm phần trăm; còn PI Lai lên +16,98%/+11,45%, tức vượt trần +11,98/+6,45 điểm phần trăm). Nguyên nhân do bộ điều khiển chỉ quan sát cửa sổ 150 công việc đã hoàn tất, trong khi hàng trăm công việc đang xếp hàng vẫn giữ nguyên hạn chờ cũ. Thứ hai, ngay cả ở kịch bản tải thay đổi theo giờ tại 64 nút, phương án tĩnh (28,00% tại +3,62% JCT) vẫn đạt hiệu quả tốt hơn PI Tweedie (20,59% ở +2,12% JCT) và giữ đúng trần hơn PI Lai (26,60% nhưng JCT vọt lên +9,67%). Do đó, nên ưu tiên PI cho vùng tải nhẹ (80–96 nút) và bổ sung cảm biến độ dài hàng đợi tức thời trước khi bật ở cụm quá tải hoặc biến động nhanh.",
    )
    _add_figure(doc, "fig9_adaptive_controller.png", "Hình 4.9: Mô-đun B: Khả năng bám ngân sách +5% JCT qua các kích thước cụm (a), phần trăm tiết kiệm tại cụm 64–96 nút (b) và quỹ đạo tự điều chỉnh hệ số chờ α_t theo thời gian trên thang logarit (c).")
    _add_para(
        doc,
        "Hình 4.9 minh họa trực quan hai chế độ hoạt động trên: panel (a) vạch rõ ranh giới vùng tải vừa đến nhẹ (bám sát mục tiêu +5% ở 64, 80, 96 nút, chỉ nhích nhẹ +5,30% ở PI Tweedie và +5,79% ở PI Lai tại 72 nút) so với vùng quá tải 32–48 nút vọt hẳn lên trên đường đứt mục tiêu; panel (c) cho thấy tham số α_t tự hạ xuống 10^-4 khi cụm tắc nghẽn và mở rộng lên dải 10^0–10^1 khi cụm thưa tải.",
    )

    _add_subsection(doc, "4.6.3. Năm phép kiểm toán chặt chẽ và dữ liệu thô gồm đơn lỗi, hủy (Mô-đun C)")
    _add_para(doc, "Năm phép kiểm toán C1–C5 kiểm tra những điểm có thể gây thiên lệch trong đánh giá:")
    _add_bullet(doc, "C1 (Bổ sung trọng số CPU vào Resource-Wait trên động cơ gốc): ", "Nâng Resource-Wait từ 35,95% lên 40,06% ở +2% JCT và 48,69% lên 49,10% ở +5%, nhưng vẫn kém CatBoost-Tweedie (58,53%) tới +9,43 điểm phần trăm theo biên Pareto (+7,83 theo điểm lưới thực đo).", numbered=True)
    _add_bullet(doc, "C2 (Lọc chặt công việc kiểm định hoàn tất trước mốc kiểm tra): ", "Loại bỏ 59/13.182 công việc Helios và 234/16.628 công việc Philly kết thúc từ mốc kiểm tra trở đi làm dịch nhẹ ngưỡng chi phí tốp 10% (τ_90 từ 57,345 → 56,816 trên Helios; 7,885 → 7,771 trên Philly) và trên phép đo kiểm tra Helios chỉ làm thay đổi kết quả dưới 0,02 điểm phần trăm (46,40% → 46,38% ở +2% và 62,01% → 62,02% ở +5%).", numbered=True)
    _add_bullet(doc, "C3 (Hạch toán đầy đủ đoạn 15 phút đầu khi tràn lại lần hai): ", "Làm giảm nhẹ biên Pareto từ 0,220 đến 1,085 điểm phần trăm (Star-Wait từ 44,12% xuống 43,62%, cơ chế lai Tweedie từ 47,22% xuống 46,40%), không đổi thứ hạng ưu thế ở các mức phụ trội thực tế.", numbered=True)
    _add_bullet(doc, "C4 (Lặp năm hạt giống cho công việc không tạm dừng được và phụ trội trên Philly): ", "Qua năm hạt giống ở +2% JCT trên Helios, Star-Wait tụt xuống trung bình 15,28 ± 13,28% ở mốc 50% (3/5 hạt giống có Pareto hợp lệ; tại 75%, 0/5 hạt giống nội suy được trên Pareto dù điểm lưới dưới trần đạt trung bình 9,84%; về 0% ở mốc 100%), trong khi cơ chế lai Tweedie duy trì 43,4%–44,8% đủ 5/5 hạt giống trong dải 25%–75% (43,42 ± 4,89% tại 50%; đạt 46,40% ở 0% và 45,88% ở 100%). Trên Philly với phụ trội nặng 5 phút + 2 phút/GPU, Star-Wait rơi còn 0,00% / 8,05% so với 13,62% / 20,03% của CatBoost-Tweedie.", numbered=True)
    _add_bullet(doc, "C5 (Đánh giá trên tập dữ liệu thô gồm cả đơn lỗi hoặc bị hủy): ", "Bảng 4.6 và Hình 4.10 trình bày kết quả trên 125.303 công việc thô của Helios (44,11% tập kiểm tra không hoàn tất chuẩn) và 111.639 công việc thô của Philly (32,47% lỗi hoặc bị hủy).", numbered=True)
    _add_uet_table(
        doc,
        ["Chính sách (Dữ liệu thô C5)", "Pareto +2%", "Đóng băng +2% (JCT)", "Pareto +5%", "Đóng băng +5% (JCT)"],
        [
            ["Helios Thô (125.303 việc, 111 nút, 44,11% không hoàn thành, s = 1,078):", "", "", "", ""],
            ["Compute-Wait thật", "60,96%", "58,50% (+1,56%)", "71,15%", "72,17% (+5,69%)"],
            ["Star-Wait gốc (0m phụ trội)", "33,14%", "21,96% (+0,61%)", "47,44%", "42,94% (+3,22%)"],
            ["Lai chọn lọc + Tweedie", "29,82%", "28,01% (+1,43%)", "39,27%", "48,30% (+7,86%*)"],
            ["CatBoost-Tweedie (0 thu hồi)", "16,96%", "17,46% (+2,16%)", "22,97%", "25,83% (+6,47%)"],
            ["Resource-Wait (No-TE)", "18,34%", "19,59% (+2,81%)", "22,81%", "36,67% (+14,42%)"],
            ["Microsoft Philly Thô (111.639 việc, 88 nút, 32,47% lỗi/hủy, s = 0,818):", "", "", "", ""],
            ["Compute-Wait thật", "25,69%", "23,57% (+1,25%)", "32,90%", "31,25% (+3,97%)"],
            ["CatBoost-Tweedie (0 thu hồi)", "14,14%", "11,02% (+1,09%)", "20,07%", "19,51% (+3,56%)"],
            ["Star-Wait gốc (0m phụ trội)", "10,88%", "9,81% (+1,65%)", "17,93%", "16,94% (+4,01%)"],
            ["Lai chọn lọc + TB lịch sử", "11,26%", "12,13% (+2,15%*)", "16,43%", "12,13% (+2,15%)"],
            ["Resource-Wait (No-TE)", "9,96%", "3,04% (+0,10%)", "14,85%", "3,04% (+0,10%)"],
        ],
        caption="Bảng 4.6: Mô-đun C5: Kết quả đối chiếu trên hai tập dữ liệu thô giữ nguyên các công việc lỗi, hủy và bị ngắt trên Helios (111 nút) và Philly (88 nút), phân tách biên Pareto nội suy với phương án đóng băng từ tập kiểm định.",
        font_pt=9.2,
        col_widths_cm=[4.8, 2.1, 3.5, 2.1, 3.5],
    )
    _add_para(
        doc,
        "Bảng 4.6 và Hình 4.10 cho thấy bức tranh phân hóa rất rõ theo đặc trưng lỗi của hai cụm. Trên Helios Thô (nơi gần 44% công việc kiểm tra dừng bất thường và thường kết thúc sớm), Star-Wait ở mức phụ trội 0 phút lọc nhanh nhóm lỗi ngắn trên đám mây để dẫn đầu biên Pareto (33,14% và 47,44%), còn cơ chế lai với Tweedie lại đạt kết quả cao nhất ở triển khai đóng băng +2% (28,01% với +1,43% JCT). Trái lại, trên Philly Thô (32,47% đơn lỗi hoặc bị hủy), CatBoost-Tweedie dẫn đầu toàn diện cả trên Pareto (14,14% và 20,07%) lẫn mọi phương án tuân thủ trần ở chế độ đóng băng tham số (11,02% ở +1,09% JCT và 19,51% ở +3,56% JCT).",
    )
    _add_figure(doc, "fig10_rigor_and_raw_trace.png", "Hình 4.10: Mô-đun C: Độ ổn định qua năm hạt giống ngẫu nhiên theo tỷ lệ công việc không tạm dừng được (a), ảnh hưởng phụ trội tỷ lệ GPU trên Philly 36 nút (b) và kết quả trên hai tập dữ liệu thô gồm đơn lỗi và hủy (c).")

    _add_subsection(doc, "4.6.4. Gói máy ảo rời rạc và thời gian khởi động đám mây (Mô-đun D)")
    _add_para(
        doc,
        "Ngoài đời thực, các nhà cung cấp đám mây thường chỉ bán máy ảo theo bậc chẵn (1, 2, 4 hoặc 8 GPU) kèm vài phút khởi động có tính phí mỗi lần mở máy, giống như thuê xe chẵn chỗ và mất thời gian chuẩn bị mỗi lượt nhận xe. Khi cộng thêm hai yếu tố này trên Helios (64 nút), hóa đơn gốc của No-Wait chỉ tăng nhẹ 0,003%–1,54%, nhưng tác động lên chính sách thu hồi lại rất mạnh như trình bày ở Bảng 4.7 và Hình 4.11.",
    )
    _add_uet_table(
        doc,
        ["Chế độ hạ tầng đám mây", "Chính sách", "Pareto +2%", "Pareto +5%", "Đóng băng (+2%/+5%)"],
        [
            ["Liên tục, khởi động 0 phút", "CatBoost-Tweedie", "44,06%", "58,53%", "27,79% / 43,62%"],
            ["Liên tục, khởi động 0 phút", "Star-Wait (0 phút phụ trội)", "43,62%", "66,03%", "21,94% / 41,87%"],
            ["Gói VM + khởi động 5 phút", "CatBoost-Tweedie", "43,81%", "57,73%", "27,94% / 43,54%"],
            ["Gói VM + khởi động 5 phút", "Star-Wait (0 phút phụ trội)", "39,19%", "63,97%", "22,51% / 37,60%"],
            ["VM + 2p khởi động + 2p+1p/GPU", "CatBoost-Tweedie", "43,96%", "58,12%*", "27,85% (+0,97) / 43,59% (+1,89)"],
            ["VM + 2p khởi động + 2p+1p/GPU", "Lai chọn lọc Tweedie", "37,72%", "55,28%", "10,92% / 10,92%"],
            ["VM + 2p khởi động + 2p+1p/GPU", "Star-Wait", "34,17%", "55,67%*", "23,63% / 31,94%"],
        ],
        caption="Bảng 4.7: Mô-đun D: Tác động của bậc máy ảo rời rạc (1/2/4/8 GPU), thời gian khởi động (2–5 phút) và phụ trội thu hồi trên Helios (64 nút). Dấu hoa thị chỉ sự đảo thứ tự giữa hai thước đo tại +5%: trên biên Pareto nội suy CatBoost-Tweedie đạt 58,12% so với 55,67% của Star-Wait, nhưng trên điểm lưới thực đo dưới trần Star-Wait nhỉnh hơn 0,14 điểm phần trăm (55,67% ở +4,34% so với 55,53% ở +3,54%).",
        font_pt=9.2,
        col_widths_cm=[4.2, 3.2, 2.0, 2.0, 4.6],
    )
    _add_figure(doc, "fig11_cloud_vm_realism.png", "Hình 4.11: Mô-đun D: Đối chiếu tác động khi lần lượt thêm bậc máy ảo rời rạc (1/2/4/8 GPU), thời gian khởi động 2–5 phút và phụ trội thu hồi trên Helios (64 nút) tại ngân sách +2% JCT (a) và +5% JCT (b).")
    _add_para(
        doc,
        "Bảng 4.7 bóc tách cơ chế “thuế kép” đánh vào các thuật toán thu hồi công việc: chỉ riêng độ trễ khởi động 5 phút trên gói VM rời rạc đã làm Star-Wait giảm 4,43 điểm phần trăm tại +2% JCT (43,62% còn 39,19%) vì mỗi công việc tràn lại lần hai phải trả phí khởi động hai lần. Khi kết hợp đồng thời bậc máy ảo rời rạc, khởi động 2 phút (2p) và phụ trội 2 phút + 1 phút/GPU (2p+1p/GPU), Star-Wait rơi tổng cộng 9,45 điểm phần trăm xuống 34,17%, còn CatBoost-Tweedie vẫn đứng vững ở 43,96% (+9,79 điểm phần trăm ở +2% JCT) và luôn nằm gọn dưới trần ở chế độ đóng băng tham số (27,85% ở +0,97% JCT và 43,59% ở +1,89% JCT). Hình 4.11 trực quan hóa độ dốc suy giảm này ở hai ngưỡng ngân sách +2% và +5% JCT.",
    )

    _add_subsection(doc, "4.6.5. Dự báo hai bước, đo phần cứng thật và thu hồi có tương quan (Mô-đun E)")
    _add_para(
        doc,
        "Một công việc dài có thể làm tăng hóa đơn vì thời lượng bị dự báo thấp hoặc vì việc tạm dừng và chuyển về cụm nội bộ tốn nhiều thời gian hơn giả định. Mô-đun E kiểm tra hai vấn đề này bằng ba phép thử riêng (Bảng 4.8 và Hình 4.12): (E1a) dự báo thời lượng qua hai bước (Two-Stage Hurdle); (E1b) đo trực tiếp trên ổ NVMe và CPU thật (ghi tuần tự kèm fsync trung bình 1.007,9 MiB/s; đọc có đệm 1.977,7 MiB/s; mỗi bước nhân ma trận 1024×1024 fp32 mất 5,32 ms với độ dao động step_CV = 0,179, P95/P50 = 1,292) để đặt tham số vật lý cho mô phỏng nhiễu đuôi nặng Student-t; và (E2) tác vụ không tạm dừng có tương quan đa GPU/theo người dùng kèm băng thông lưu trạng thái 10–40 Gbps.",
    )
    _add_uet_table(
        doc,
        ["Nhóm thử nghiệm / Kịch bản", "Chính sách", "Nội suy +2%", "Nội suy +5%", "Đã khóa (+2% / +5%)"],
        [
            ["E1a: Dự báo chuẩn (Top10 Rec 37,91%)", "CatBoost-Tweedie", "44,06%", "58,53%", "27,79% / 43,62%"],
            ["E1a: Hai tầng đuôi (Top10 Rec 38,59%)", "Two-Stage Hurdle", "43,60%", "57,28%", "14,66% / 14,66%"],
            ["E1a: Hurdle nội bộ γ=1,35 (Top10 40,71%)", "Hurdle-Power 1.35", "43,53%", "61,60%", "36,02% / 35,49%"],
            ["E1b: Độ nhạy đo thử Gaussian (e=0,13, 1p)", "VIP 10% Gauss 1m", "56,94%", "73,66%", "42,05% / 52,65%"],
            ["E1b: Student-t (df=3), 15% lỗi đo (2p)", "VIP 10% Heavy-Tail", "56,29%", "73,48%", "36,30% / 47,78%"],
            ["E2: Ngẫu nhiên 49,5% (BW vô hạn)", "Star-Wait / Lai", "16,55% / 44,25%", "— / 63,45%", "7,71% / 43,34% (+5%)"],
            ["E2: Theo user 31,4% (BW vô hạn)", "Star-Wait / Lai", "— / 43,44%", "— / 60,32%", "14,96% / 40,67% (+5%)"],
            ["E2: Đa GPU >=4 / đa nút 33,9% (BW vô hạn)", "Star-Wait / Lai", "6,25% / 43,29%", "6,30% / 59,44%", "6,06% / 33,93% (+5%)"],
            ["E2: Đa GPU 33,9% + BW 25 Gbps", "Star-Wait / Lai", "4,69% / 44,94%", "4,93% / 60,86%", "4,69% / 34,56% (+5%)"],
            ["E2: Đa GPU 33,9% + BW 10 Gbps", "Star-Wait / Lai", "4,68% / 44,80%", "4,97% / 60,76%", "4,68% / 34,54% (+5%)"],
        ],
        caption="Bảng 4.8: Mô-đun E: Tổng hợp kết quả dự báo hai bước (E1a), độ nhạy đo thử dưới nhiễu nặng Student-t tham số hóa từ phép đo phần cứng thật (E1b) và tác động khi tác vụ không tạm dừng có tương quan đa GPU/theo người dùng kèm băng thông lưu trạng thái 10–40 Gbps (E2) trên Helios 64 nút.",
        font_pt=8.8,
        col_widths_cm=[4.9, 2.7, 2.4, 2.4, 3.6],
    )
    _add_figure(doc, "fig12_module_e_tail_contention.png", "Hình 4.12: Mô-đun E: Cải thiện khôi phục đuôi Two-Stage Hurdle và độ nhạy đo thử VIP 10% dưới nhiễu đuôi nặng (a); suy giảm của Star-Wait khi tác vụ đa GPU/theo người dùng không tạm dừng được và chịu nghẽn băng thông 10–40 Gbps (b).")
    _add_bullet(doc, "E1a (Dự báo hai bước): ", "Hurdle-Power 1.35 nâng tỷ lệ nhận diện tốp 10% chi phí lên 40,71%, giảm MAE xuống 158,6 phút (trung vị 7,61 phút) và đạt 61,60% biên nội suy (+5% JCT); cấu hình đã khóa +5% đạt 35,49% do chưa quét lại thang hệ số trên tập kiểm định.")
    _add_bullet(doc, "E1b (Đo phần cứng và độ nhạy nhiễu nặng): ", "Dưới nhiễu đuôi nặng Student-t (df = 3) kèm 15% thất bại đo thử (2 phút), cổng VIP 10% vẫn giữ 56,29% (+2%) và 73,48% (+5%) biên nội suy.")
    _add_bullet(doc, "E2 (Thu hồi có tương quan và nghẽn băng thông): ", "Khi 33,90% tác vụ đa GPU không tạm dừng được, biên nội suy +2% của Star-Wait giảm xuống 6,25% (băng thông vô hạn) và còn 4,68%–4,69% trong dải 10–40 Gbps, trong khi Lai chọn lọc Tweedie vẫn giữ ổn định 44,80%–44,98% (+2%) và 60,76%–60,88% (+5%) xuyên suốt 40 -> 10 Gbps.")

    _add_subsection(doc, "4.6.6. Hạn mức GPU đám mây, giá Spot biến động, thu hồi Spot và phí truyền ra (Mô-đun F)")
    _add_para(
        doc,
        "Khi đám mây chạm hạn mức GPU, công việc chuyển ra ngoài vẫn có thể phải xếp hàng. Hóa đơn còn phụ thuộc vào giá thuê tại thời điểm chạy, phí truyền dữ liệu ra ngoài (egress) và khả năng nhà cung cấp thu hồi máy Spot giữa chừng. Khi hạch toán đầy đủ cả đoạn thăm dò 15 phút đầu của Star-Wait qua hạn mức (128–512 GPU), giá Spot chu kỳ ngày đêm (±30% + đỉnh 2,5×), phí egress $0,09/GB và nhà cung cấp thu hồi máy Spot 5%/giờ, biên nội suy của Star-Wait giảm còn 31,28% (+2%) và 43,08% (+5%), trong khi CatBoost-Tweedie dẫn đầu ở 46,69% / 59,94% (vượt +15,41 và +16,86 đ%; Price-Aware Tweedie đạt 45,78% cấu hình đã khóa ở +5% JCT) (Bảng 4.9, Hình 4.13).",
    )
    _add_uet_table(
        doc,
        ["Thị trường đám mây", "Chính sách", "Nội suy +2%", "Nội suy +5%", "Đã khóa (+2% / +5%)", "Hết máy / Spot"],
        [
            ["Vô hạn, giá cố định", "CB-Tweedie / Star-Wait", "44,06 / 43,62%", "58,53 / 66,03%", "27,79 / 43,62% (TW)", "0 / 0"],
            ["Hạn mức 512 GPU", "CB-Tweedie / Star-Wait", "42,85 / 42,04%", "55,62 / 62,29%", "27,65 / 41,97% (TW)", "0 / 0"],
            ["Hạn mức 256 GPU", "CB-Tweedie / Star-Wait", "43,23 / 42,67%", "56,03 / 62,46%", "27,65 / 41,97% (TW)", "80 / 108 (0 Spot)"],
            ["Hạn mức 128 GPU", "CB-Tweedie / Star-Wait", "79,54 / 90,47%", "85,36 / 91,79%", "41,97 / 43,47% (+5)", "499 / 802 (0 Spot)"],
            ["Spot + Egress (256G)", "CatBoost-Tweedie", "46,65%", "59,86%", "38,31% / 44,93%", "85 / 0"],
            ["Spot + Egress (256G)", "Price-Aware Tweedie", "46,30%", "58,99%", "28,92% / 45,73%", "80 / 0"],
            ["Spot + Egress (256G)", "Lai chọn lọc Tweedie", "44,00%", "55,87%", "32,20% / 32,20%", "82 / 0"],
            ["Spot + Egress (256G)", "Star-Wait", "31,16%", "45,43%", "29,11% / 31,16%", "117 / 0"],
            ["Spot + Egress + Thu hồi 5%/h", "CatBoost-Tweedie", "46,69%", "59,94%", "38,29% / 44,98%", "85 / 126"],
            ["Spot + Egress + Thu hồi 5%/h", "Price-Aware Tweedie", "46,29%", "59,09%", "28,89% / 45,78%", "80 / 122"],
            ["Spot + Egress + Thu hồi 5%/h", "Lai chọn lọc Tweedie", "45,63%", "55,90%", "32,31% / 32,31%", "82 / 117"],
            ["Spot + Egress + Thu hồi 5%/h", "Star-Wait", "31,28%", "43,08%", "28,06% / 31,28%", "117 / 119"],
        ],
        caption="Bảng 4.9: Mô-đun F: Ảnh hưởng của hạn mức đám mây (128–512 GPU), giá Spot theo chu kỳ ngày đêm, phí truyền ra (egress) và xác suất nhà cung cấp thu hồi máy Spot 5%/giờ trên Helios (64 nút).",
        font_pt=8.5,
        col_widths_cm=[3.2, 3.0, 2.2, 2.2, 3.2, 2.2],
    )
    _add_figure(doc, "fig13_module_f_cloud_market.png", "Hình 4.13: Mô-đun F: Ảnh hưởng của hạn mức GPU đám mây (128–512 GPU), giá Spot biến động theo chu kỳ kèm đỉnh cao điểm, nhà cung cấp thu hồi máy Spot 5%/giờ và phí truyền ra ở ngưỡng +2% JCT (a) và +5% JCT (b).")

    _add_subsection(doc, "4.6.7. Dị thể GPU/liên nút trên đám mây và nghẽn mạng WAN theo dung lượng (Mô-đun G)")
    _add_para(
        doc,
        "Một công việc có thể được cấp GPU sớm hơn trên đám mây nhưng vẫn hoàn thành muộn nếu GPU chậm hơn, các nút trao đổi chậm hoặc dữ liệu phải chờ truyền qua đường mạng dùng chung. Bảng 4.10 và Hình 4.14 đối chiếu năm môi trường từ đồng nhất đến đám mây chậm đa nút kèm nghẽn WAN 10–25 Gbps. Ở chế độ khắc nghiệt nhất (Cloud 1,25×, liên nút 40%, WAN 10 Gbps), Hetero-Aware Tweedie đạt 86,78% (+2%) và 90,79% (+5%) trên biên nội suy; ở cấu hình đã khóa +2%, phương pháp đạt từ 54,45% đến 70,39% qua ba kịch bản dị thể (đạt 70,39% ở kịch bản 1,25× / WAN 10 Gbps, vượt Tweedie thường 28,88% tới +41,51 đ%) mà không dùng bất kỳ thông tin tương lai nào.",
    )
    _add_uet_table(
        doc,
        ["Môi trường dị thể & WAN", "Chính sách", "Nội suy +2%", "Nội suy +5%", "Đã khóa +2%", "Đã khóa +5%"],
        [
            ["Đồng nhất, 0p trễ", "CB-Tweedie / Star-Wait", "42,85 / 42,04%", "55,62 / 62,29%", "27,65 / 21,21%", "41,97 / 34,19%"],
            ["Đồng nhất, +15p tĩnh", "CB-Tweedie / Star-Wait", "41,42 / 36,01%", "54,25 / 55,46%", "27,39 / 13,75%", "41,47 / 33,04%"],
            ["Cloud 0,8×, δ=0,2, 25G", "CatBoost-Tweedie", "67,87%", "75,72%", "28,50%", "58,76%"],
            ["Cloud 0,8×, δ=0,2, 25G", "Hetero-Aware Tweedie", "69,91%", "76,10%", "54,45%", "62,71%"],
            ["Cloud 0,8×, δ=0,2, 25G", "Star-Wait", "58,41%", "78,02%", "46,75%", "58,41%"],
            ["Cloud 1,0×, δ=0,2, 25G", "CatBoost-Tweedie", "69,71%", "78,64%", "28,50%", "58,74%"],
            ["Cloud 1,0×, δ=0,2, 25G", "Hetero-Aware Tweedie", "68,82%", "80,01%", "63,14%", "56,90%"],
            ["Cloud 1,0×, δ=0,2, 25G", "Star-Wait", "63,22%", "78,36%", "47,01%", "56,06%"],
            ["Cloud 1,25×, δ=0,4, 10G", "CatBoost-Tweedie", "81,20%", "88,13%", "28,88%", "64,53%"],
            ["Cloud 1,25×, δ=0,4, 10G", "Hetero-Aware Tweedie", "86,78%", "90,79%", "70,39%", "81,06%"],
            ["Cloud 1,25×, δ=0,4, 10G", "Lai chọn lọc Tweedie", "81,23%", "87,29%", "49,08%", "64,92%"],
            ["Cloud 1,25×, δ=0,4, 10G", "Star-Wait", "81,91%", "84,55%", "53,32%", "63,16%"],
        ],
        caption="Bảng 4.10: Mô-đun G: Tác động của chênh lệch tốc độ GPU/liên nút đám mây (kappa_gpu, delta_comm) và truyền tải WAN chia sẻ theo dung lượng công việc trên Helios (64 nút).",
        font_pt=8.5,
        col_widths_cm=[3.2, 3.2, 2.3, 2.3, 2.5, 2.5],
    )
    _add_figure(doc, "fig14_module_g_heterogeneity.png", "Hình 4.14: Mô-đun G: Tác động của chênh lệch tốc độ GPU/liên nút và truyền tải dữ liệu WAN chia sẻ theo dung lượng công việc trên biên nội suy +2% JCT (a) và cấu hình đã khóa từ tập kiểm định +2% JCT (b).")

    _add_subsection(doc, "4.6.8. Công bằng giữa người dùng và cam kết SLA việc ưu tiên cao (Mô-đun H)")
    _add_para(
        doc,
        "Thời gian hoàn thành trung bình của cả cụm có thể thay đổi ít trong khi một nhóm người dùng phải chờ lâu hơn hoặc một số việc ưu tiên trễ cam kết. Bảng 4.11 và Hình 4.15 theo dõi đồng thời cả hai hệ quả trên Helios (64 nút) và Philly (36 nút). Nhờ đặt giới hạn 1 phút cho ngân sách chờ mỗi lượt của việc ưu tiên và giới hạn nhân quả lạm phát người dùng ở 1,15, SLA-Fair Tweedie đưa tỷ lệ vi phạm cam kết từ 1,61% (Helios) và 3,35% (Philly) về 0,00% trên cả hai cụm, nâng chỉ số Jain lên 0,9955 và 0,9510 (đổi lại biên nội suy +5% giảm từ 55,62% còn 37,36% trên Helios và từ 20,03% còn 17,16% trên Philly).",
    )
    _add_uet_table(
        doc,
        ["Cụm / Chính sách", "Nội suy +5%", "Đã khóa +5%", "P95 / P99 (h)", "Jain", "P90 lạm phát", "Vi phạm SLA"],
        [
            ["Helios: No-Wait", "0,00%", "0,00%", "12,63 / 63,87", "1,0000", "1,000", "0,00%"],
            ["Helios: CB-Tweedie", "55,62%", "41,97%", "12,91 / 64,06", "0,9860", "1,067", "1,61%"],
            ["Helios: SLA-Fair Tweedie", "37,36%", "35,36%", "12,88 / 64,00", "0,9955", "1,046", "0,00%"],
            ["Helios: Star-Wait", "62,29%", "34,19%", "13,12 / 64,06", "0,9981", "1,065", "1,03%"],
            ["Helios: Lai Tweedie", "60,22%", "45,48%", "13,12 / 64,06", "0,9966", "1,070", "1,07%"],
            ["Philly: No-Wait", "0,00%", "0,00%", "22,84 / 79,26", "1,0000", "1,000", "0,00%"],
            ["Philly: CB-Tweedie", "20,03%", "20,94%", "24,28 / 81,19", "0,9381", "1,569", "3,35%"],
            ["Philly: SLA-Fair Tweedie", "17,16%", "16,37%", "24,22 / 81,27", "0,9510", "1,443", "0,00%"],
            ["Philly: Star-Wait", "13,54%", "11,41%", "24,04 / 79,49", "0,9784", "1,170", "2,46%"],
            ["Philly: Lai Tweedie", "14,60%", "12,27%", "23,78 / 80,22", "0,9740", "1,148", "2,70%"],
        ],
        caption="Bảng 4.11: Mô-đun H: Chỉ số công bằng người dùng (Jain), lạm phát P90 người dùng (worst-10%), độ trễ đuôi P95/P99 và tỷ lệ vi phạm SLA trên 20% tác vụ ưu tiên cao tại ngân sách +5% JCT.",
        font_pt=8.5,
        col_widths_cm=[3.2, 2.0, 2.2, 2.5, 1.7, 2.2, 2.2],
    )
    _add_figure(doc, "fig15_module_h_fairness_sla.png", "Hình 4.15: Mô-đun H: Đối chiếu mức lạm phát phân vị 90 theo người dùng (a) và tỷ lệ vi phạm cam kết SLA trên nhóm 20% tác vụ ưu tiên cao (b) trên Helios và Microsoft Philly.")

    _add_subsection(doc, "4.6.9. Guardrail PI ở vùng quá tải, trôi phân bố Q1–Q4 và lỗi hạ tầng (Mô-đun I)")
    _add_para(
        doc,
        "Khi hàng đợi dài lên nhanh, bộ điều khiển dựa trên các công việc đã hoàn thành có thể phản ứng quá muộn. Mô-đun I tách ba phép thử riêng (Bảng 4.12, Hình 4.16):",
    )
    _add_bullet(doc, "I1 (Guardrail PI siết hạn chờ sớm): ", "Đạt 0/22 cấu hình vượt trần JCT trung bình trên cả Helios (tại 32 nút, s = 1,741: hạ +18,71% xuống +1,59% với tiết kiệm gấp 4,5× lên 5,57%) lẫn Philly (hạ +20,71% ở 44 nút xuống +1,74%), đồng thời sửa ca lỗ −5,31% ở 72 nút thành +26,21%. Lưu ý trần được bảo đảm theo JCT trung bình toàn chạy; trong cửa sổ ngắn 500 việc, tỷ lệ chờ/thời lượng đỉnh vẫn có thể lên tới 33,8% ở một số cấu hình.")
    _add_bullet(doc, "I2 (Cập nhật trượt nhân quả Q1–Q4): ", "Giữ nguyên siêu tham số Tweedie và mở rộng tập huấn luyện theo từng quý giúp giảm MAE đều ở Q2–Q4 (−2,4 đến −4,2 phút) và tăng biên độ dự báo đuôi Q4 thêm +11,6% (511,9 -> 571,6 phút).")
    _add_bullet(doc, "I3 (Lỗi nút Poisson, straggler và thu hồi Spot): ", "Dưới lỗi nút MTBF 12h (3.831–3.966 lượt khởi động lại), 1.042 straggler 2× và 113–141 lượt nhà cung cấp thu hồi máy Spot, tiết kiệm +5% vẫn giữ 56,23% (CB-Tweedie), 58,90% (Lai Tweedie) và 59,11% (Star-Wait).")
    _add_uet_table(
        doc,
        ["Thành phần / Kịch bản", "Phương án", "Tiết kiệm +2% / +5%", "Tăng JCT / Sai số", "Ghi chú / Thống kê thực tế"],
        [
            ["I1: Helios 32 nút (s = 1,741)", "PI cũ / Guardrail (+2%)", "4,74% / 1,30%", "+13,84% / +0,63%", "Vượt +11,84 -> -1,37 đ%"],
            ["I1: Helios 32 nút (s = 1,741)", "PI cũ / Guardrail (+5%)", "1,24% / 5,57%", "+18,71% / +1,59%", "Gấp 4,5× tiết kiệm; 0 vượt trần"],
            ["I1: Helios 40 nút (s = 1,392)", "PI cũ / Guardrail (+5%)", "11,70% / 4,62%", "+14,41% / +1,72%", "Phanh TB 0,477 (67,6% nhịp)"],
            ["I1: Helios 72 nút (s = 0,774)", "PI cũ / Guardrail (+2%)", "-5,31% / 26,21%", "+4,93% / +0,60%", "Sửa âm tiết kiệm +31,5 đ%"],
            ["I1: Helios 80–96 nút (s <= 0,696)", "Guardrail PI (+2% / +5%)", "36,20–99,75%", "+0,17%–+0,99%", "0/16 cấu hình Helios vượt trần"],
            ["I1: Philly 28–44 nút (s=0,777–1,222)", "PI cũ / Guardrail (+5%)", "7,49–20,07% / 4,84–7,69%", "+6,25–20,71% / <= +2,41%", "0/6 cấu hình Philly vượt trần"],
            ["I2: Phần tư Q2 -> Q3 -> Q4", "Tweedie tĩnh", "—", "MAE 219,6->148,2->145,8p", "Đuôi tốp 10%: 517,3->559,1->511,9p"],
            ["I2: Phần tư Q2 -> Q3 -> Q4", "Huấn luyện trượt", "—", "MAE 217,2->144,0->142,6p", "Đuôi tốp 10%: 535,5->631,2->571,6p"],
            ["I3: MTBF 24h, 5% strag, 2% Spot", "CB-TW / Lai / Star-Wait", "+5%: 63,98 / 67,63 / 76,59%", "—", "1.839–1.937 restart; 512 strag"],
            ["I3: MTBF 12h, 10% strag, 5% Spot", "CB-TW / Lai / Star-Wait", "+2%: 40,53/42,18/51,96%; +5%: 56,23/58,90/59,11%", "—", "3.831–3.966 restart; 113–141 Spot"],
        ],
        caption="Bảng 4.12: Mô-đun I: Khả năng giữ dưới trần JCT của Guardrail PI (I1), hiệu quả cập nhật trượt nhân quả qua bốn phần tư Q1–Q4 (I2) và độ bền trước lỗi nút, straggler và thu hồi Spot (I3).",
        font_pt=8.5,
        col_widths_cm=[3.6, 2.9, 3.1, 3.1, 3.3],
    )
    _add_figure(doc, "fig16_module_i_pi_drift_faults.png", "Hình 4.16: Mô-đun I: Guardrail PI giữ dưới trần JCT ở vùng quá tải s > 1,4 (a) trong khi giữ vững tiết kiệm vùng tải nhẹ 72–96 nút (b); cải thiện khôi phục đuôi và giảm MAE khi huấn luyện trượt Q1–Q4 (c); và độ bền dưới lỗi phần cứng nút, straggler và thu hồi Spot (d).")

    _add_subsection(doc, "4.6.10. Chuyển việc về khi cụm nội bộ có GPU trống (Mô-đun J)")
    _add_para(
        doc,
        "Khi cụm nội bộ vừa có GPU trống, việc nào đang chạy trên đám mây đủ điều kiện chuyển về? Thay vì kéo công việc từ đám mây về chờ thêm một lượt trong hàng đợi nội bộ như Star-Wait gốc, Mô-đun J (Pull-on-Free Migration) để công việc tiếp tục chạy trên đám mây cho tới đúng lúc cụm nội bộ giải phóng đủ GPU trống, rồi mới kéo việc hỗ trợ lưu trạng thái (đã chạy >= 15 phút, ưu tiên chi phí còn lại ước tính từ t_hat_j lớn nhất) về chạy tiếp từ điểm lưu trạng thái (checkpoint-resume). Bảng 4.13 và Hình 4.17 tổng hợp kết quả 100% nhân quả trên cả Helios (64 nút) và Microsoft Philly (36 nút).",
    )
    _add_uet_table(
        doc,
        ["Cụm / Chế độ hạ tầng", "Chính sách", "Nội suy +0,5%", "Nội suy +2%", "Nội suy +5%", "Đã khóa +2% (JCT)", "Đã khóa +5% (JCT)"],
        [
            ["Helios: Lý tưởng (0p phụ phí)", "Pull Không-TE", "—", "—", "—", "45,79% (+0,00%)", "45,79% (+0,00%)"],
            ["Helios: Lý tưởng (0p phụ phí)", "Pull + Tweedie", "47,44%", "57,86%", "70,55%", "46,42% (+0,38%)", "57,71% (+1,94%)"],
            ["Helios: VM + 2p + 2p+1p/GPU", "Pull Không-TE", "—", "—", "—", "39,86% (+0,29%)", "39,86% (+0,29%)"],
            ["Helios: VM + 2p + 2p+1p/GPU", "Pull + Tweedie", "40,83%", "52,35%", "65,42%", "41,76% (+0,65%)", "53,39% (+2,21%)"],
            ["Helios: 33,9% đa GPU không dừng + VM", "Pull Không-TE", "—", "—", "—", "-0,77% (+0,12%)", "-0,77% (+0,12%)"],
            ["Helios: 33,9% đa GPU không dừng + VM", "Pull + Tweedie", "14,76%", "41,32%", "60,76%", "11,76% (+0,37%)", "39,19% (+1,59%)"],
            ["Philly: Lý tưởng (0p phụ phí)", "Pull Không-TE", "—", "—", "—", "25,56% (+0,00%)", "25,56% (+0,00%)"],
            ["Philly: Lý tưởng (0p phụ phí)", "Pull + Tweedie", "25,31%", "26,37%", "28,21%", "25,82% (+1,58%)", "28,37% (+5,55%)"],
            ["Philly: VM + 2p + 2p+1p/GPU", "Pull Không-TE", "—", "—", "—", "22,95% (+0,44%)", "22,95% (+0,44%)"],
            ["Philly: VM + 2p + 2p+1p/GPU", "Pull + Tweedie", "23,00%", "24,34%", "27,79%", "24,17% (+1,89%)", "28,49% (+5,87%)"],
        ],
        caption="Bảng 4.13: Mô-đun J: Kết quả cơ chế chuyển việc về khi cụm nội bộ có GPU trống (Pull-on-Free Migration, 100% nhân quả, hạch toán đủ khởi động máy ảo và phụ phí đóng gói/khôi phục) trên Helios (64 nút) và Microsoft Philly (36 nút).",
        font_pt=8.4,
        col_widths_cm=[3.5, 2.3, 1.8, 1.8, 1.8, 2.4, 2.4],
    )
    _add_figure(doc, "fig17_module_j_pull_migration.png", "Hình 4.17: Mô-đun J: Biên nội suy của cơ chế chuyển việc về khi cụm nội bộ có GPU trống (Pull-on-Free + Tweedie, 100% nhân quả) so với Compute-Wait biết trước thật, Star-Wait gốc và CatBoost-Tweedie trên Helios 64 nút (a) và Microsoft Philly 36 nút (b).")
    _add_bullet(doc, "Vượt Star-Wait tại các mốc đối chứng (+2% và +5% JCT) ở Helios: ", "Ở chế độ lý tưởng, Pull-on-Free + Tweedie đạt 47,44% (+0,5%), 57,86% (+2%, bám sát 58,65% của biết trước thật và vượt Star-Wait +13,74 đ%) và 70,55% (+5%). Dưới gói VM + 2p khởi động + 2p+1p/GPU, hiệu quả vẫn đạt 52,35% (+2%) và 65,42% (+5%), vượt Star-Wait cùng chế độ (34,17% / 55,67%) tới +18,18 và +9,75 đ%. Bản Không-TE cũng đạt 45,79% tại đúng 0,00% JCT (lý tưởng) và 39,86% tại +0,29% JCT (VM thực tế).")
    _add_bullet(doc, "Lặp lại ưu thế trên Microsoft Philly (36 nút), kèm lưu ý vượt nhẹ trần ở cấu hình khóa +5%: ", "Đạt 26,37% (+2%) và 28,21% (+5%) ở chế độ lý tưởng — cao hơn cả Compute-Wait biết trước thật (15,81% và 27,65%) vì Compute-Wait chỉ giữ chờ lúc nộp mà không đưa việc về khi cụm trống sau đó — và giữ 24,34% / 27,79% dưới gói VM thực tế. Cấu hình đã khóa +2% giữ đúng dưới trần (25,82% ở +1,58% lý tưởng; 24,17% ở +1,89% VM), còn cấu hình đã khóa +5% vượt nhẹ trần (+5,55% và +5,87% JCT).")
    _add_bullet(doc, "Cộng hưởng rõ giữa dự báo Tweedie và cơ chế chuyển việc về: ", "Khi 33,9% công việc đa GPU không tạm dừng được (kèm VM + khởi động + phụ phí), bản không giữ chờ (Pull Không-TE) giảm về −0,77% vì không đưa được các việc đắt nhất về; ngược lại, Pull-on-Free + Tweedie dùng dự báo ban đầu để giữ nhóm đa GPU khó tạm dừng ở cụm nội bộ và chỉ kéo về các việc hỗ trợ lưu trạng thái, nhờ đó vẫn đạt 41,32% (+2%) và 60,76% (+5%) (tham khảo mức 4,69% / 4,93% của Star-Wait ở kịch bản tương quan E2 băng thông 25 Gbps).")
    _add_bullet(doc, "Ranh giới so sánh minh bạch: ", "Mô-đun J giả định công việc hỗ trợ lưu–phục hồi trạng thái (checkpoint-resume) thay vì chạy lại từ đầu như Star-Wait gốc, đồng thời hạch toán đầy đủ thời gian đã chạy, khởi động máy ảo và phụ phí chuyển giao.")

    _add_subsection(doc, "4.6.11. Cổng kéo thích ứng (Adaptive Pull Gate), đa tải khóa trên tập kiểm định và đo thực trên GPU CUDA")
    _add_para(
        doc,
        "Để xử lý triệt để ranh giới nghẽn tài nguyên khi tỷ lệ việc đa GPU không tạm dừng cao (33,9% trên Helios) và kiểm chứng khả năng triển khai thực tế, nhóm bổ sung cơ chế bảo vệ dung lượng VIP nhân quả (Adaptive Pull Gate) kết hợp ba phép kiểm chứng mở rộng (Hình 4.18 và Hình 4.19):",
    )
    _add_bullet(doc, "Cổng kéo thích ứng trên 5 hạt giống và quét đa tải 6 quy mô cụm (val-frozen): ", "Trên Helios 64 nút (33,9% đa GPU không dừng + VM), Adaptive Pull Gate nâng kết quả 5 hạt giống từ 41,28 ± 0,09% / 59,86 ± 1,24% lên 44,07 ± 0,02% / 61,24 ± 0,00% (p_90 = 2,76 giờ), đồng thời thắng toàn bộ 12/12 ô cấu hình khóa trên tập kiểm định (val-frozen) qua 6 quy mô cụm Helios (48/64/80 nút) và Philly (28/36/44 nút) dưới chế độ VM + 2p khởi động + 2p+1p/GPU (Hình 4.18).")
    _add_bullet(doc, "Độ nhạy siêu tham số, lỗi khôi phục checkpoint 0%–10% và độ trễ CPU: ", "Khi thay đổi ngưỡng tuổi đám mây từ 5–20 phút hoặc quét 9 tổ hợp tham số cổng bảo vệ, tiết kiệm giữ ổn định trong biên hẹp. Dưới tỷ lệ lỗi khôi phục ngẫu nhiên tới 10% (có rollback nguyên tử và hạch toán đủ phí thất bại), tiết kiệm +2% chỉ giảm nhẹ 52,34% -> 50,63% (+5% giữ 65,63%). Thời gian suy luận CatBoost-Tweedie đơn luồng trên CPU đạt p_50 = 1,04 ms, p_95 = 1,46 ms, p_99 = 1,94 ms/việc (0,0035 ms/việc theo lô 1.000 việc) — hoàn toàn không đáng kể.")
    _add_bullet(doc, "Kiểm chứng chuyển giao thực trên GPU CUDA vật lý và mạng WAN 2 nút: ", "Trên GPU NVIDIA GeForce RTX 2050 (PyTorch 2.11.0+cu128, bài kiểm chuẩn 40 việc với lưu/khôi phục thực 1:1 kích thước 14,53 MB: 64,11 ms lưu NVMe + fsync, 32,11 ms khôi phục CUDA, 100% khớp bước huấn luyện và 1/1 phát hiện hủy an toàn gói lỗi SHA-256), Adaptive Pull + Tweedie chỉ thực hiện 5 lượt kéo chọn lọc (0 tràn lại vòng hai) đạt +19,39% tiết kiệm ở +5,34% JCT so với −2,01% ở +13,49% JCT của Star-Wait+ckpt-res (Hình 4.19b). Thử nghiệm chuyển giao thực qua WAN Tailscale giữa hai máy vật lý (RTX 3060 12GB -> RTX 2050 4GB, gói 27,8 MB) đo được 33,7 ms lưu đĩa, 62,56 giây truyền WAN (0,44 MB/s, chiếm 97,1%) và 1,85 giây khôi phục CUDA (100% khớp SHA-256), xác nhận truyền WAN là nút cổ chai chủ đạo trên liên kết băng thông hẹp.")
    _add_figure(doc, "fig18_q1_adaptive_multiload.png", "Hình 4.18: Đánh giá mở rộng Cổng kéo thích ứng (Adaptive Pull Gate): (a) trung bình ± độ lệch chuẩn qua 5 hạt giống trên Helios 64 nút (33,9% đa GPU không dừng + VM); (b) quét đa tải qua 6/6 quy mô cụm Helios (48/64/80 nút) và Philly (28/36/44 nút) ở mốc +2% JCT.")
    _add_figure(doc, "fig19_q1_sensitivity_and_gpu_testbed.png", "Hình 4.19: Độ bền triển khai và đo thực trên GPU CUDA: (a) khả năng chịu lỗi khôi phục checkpoint 0%–10% (rollback nguyên tử) và độ nhạy siêu tham số; (b) bài kiểm chuẩn lập lịch 40 việc thực thi lưu/khôi phục CUDA 1:1 trên NVIDIA GeForce RTX 2050.")

    _add_section(doc, "4.7. Thảo luận và giới hạn diễn giải")
    _add_subsection(doc, "4.7.1. Tổng hợp kết quả và phạm vi chứng minh")
    _add_para(
        doc,
        "Bảng 4.14 đối chiếu toàn bộ các chính sách gốc và giải pháp cải tiến trên cùng những kịch bản tiêu biểu từ +2% đến +5% JCT (theo biên nội suy), còn Bảng 4.15 tóm tắt từng nhóm phép kiểm tra kèm ranh giới kết luận mà dữ liệu hiện tại cho phép và chưa cho phép rút ra.",
    )
    _add_uet_table(
        doc,
        ["Phương pháp", "Dự báo", "Đưa về", "Helios (+2/+5)", "Philly (+2/+5)", "Phụ phí nặng / VM", "Không tạm dừng (+2%)"],
        [
            ["No-Wait gốc [4]", "Không", "Không", "0,0% / 0,0%", "0,0% / 0,0%", "0,0% / 0,0%", "0,0%"],
            ["Constant-Wait gốc", "Không", "Không", "3,3% / 10,9%", "—", "—", "—"],
            ["Resource-Wait (GPU)", "Không", "Không", "36,0% / 48,7%", "6,8% / 11,8%", "36,0% / 48,7%", "36,0%"],
            ["Compute-Wait thật", "Biết thật", "Không", "58,6% / 82,1%", "15,8% / 27,7%", "58,6% / 82,1%", "58,6%"],
            ["Gaussian 50% (A.6)", "Giả lập", "Không", "51,8% / 73,6%", "15,2% / 23,6%", "51,8% / 73,6%", "51,8%"],
            ["Star-Wait gốc (No-TE)", "Không", "Chờ lại", "44,1% / 66,3%", "6,2% / 14,9%", "25,3% / 43,3%", "23,7% (C4 15,3%; mất biên 75%)"],
            ["Trung bình lịch sử", "Nộp đơn", "Không", "25,5% / 49,7%", "11,6% / 18,3%", "25,5% / 49,7%", "25,5%"],
            ["CatBoost-Tweedie", "Nộp đơn", "Không", "44,1% / 58,5%", "12,8% / 20,2%", "42,6% / 57,0%", "44,1%"],
            ["Tweedie lũy thừa (γ=1,6)", "Nộp đơn", "Không", "42,3% / 62,2%", "—", "—", "—"],
            ["Lai chọn lọc + TB LS", "Nộp đơn", "Tùy chọn", "44,3% / 56,8%", "8,7% / 17,6%", "28,2% / 55,2%", "37,4 ± 7,3%"],
            ["Lai chọn lọc + Tweedie", "Nộp đơn", "Tùy chọn", "47,2% / 62,4%", "7,7% / 17,5%", "29,2% / 45,7%", "45,3 ± 1,8% (C4 43,4 ± 4,9%)"],
            ["Mô phỏng VIP 10% (1m)", "Tín hiệu đo", "Không", "58,2% / 75,0%", "17,2% / 26,1%", "58,2% / 75,0%*", "58,2% / 75,0%*"],
            ["Pull-on-Free + Tweedie (J)", "Nộp đơn", "Khi trống", "57,9% / 70,5%", "26,4% / 28,2%", "52,4% / 65,4%", "41,3% / 60,8% †"],
        ],
        caption="Bảng 4.14: Đối chiếu đa tiêu chí (biên nội suy) giữa các chính sách của bài báo Starburst gốc và các phương án cải tiến đề xuất trên Helios (64 nút) và Philly (36 nút). Dấu * đánh dấu giá trị ngoại suy từ kịch bản 0 thu hồi; dấu † ở dòng Mô-đun J là kịch bản 33,9% đa GPU không dừng kèm VM + 2p + 2p+1p/GPU.",
        font_pt=8.4,
        col_widths_cm=[3.2, 1.7, 1.6, 2.3, 2.3, 2.2, 2.7],
    )
    _add_para(
        doc,
        "Cả Bảng 4.14 lẫn Bảng 4.15 đều cho thấy không có một thuật toán duy nhất thống trị tuyệt đối mọi bối cảnh: mỗi phương pháp phát huy thế mạnh rõ rệt trong những điều kiện hạ tầng tương ứng và cần tránh các vùng ngoài phạm vi kiểm chứng.",
    )
    _add_uet_table(
        doc,
        ["Phép kiểm tra", "Kết quả chính", "Hỗ trợ kết luận", "Chưa hỗ trợ"],
        [
            ["Tái lập Hình 7–16", "10/14 chuỗi lệch <= 9,10 × 10^-9; 4 chuỗi biên lệch 2,98 × 10^-3 – 8,63 × 10^-2", "Đầu ra mô phỏng khớp sát xu hướng và phần lớn đường cong PDF gốc", "Khẳng định trùng từng điểm ở các điểm biên không dùng dự báo"],
            ["Phân tích co đuôi (Khoảng trống 1)", "CatBoost-Log tụt còn 40,52%; các phép co giữ ρ_rt = 1,000 vẫn tụt xuống 64,37–73,78%", "Thứ hạng thời lượng hoàn hảo là chưa đủ; co biên độ đuôi gây sụt hiệu quả", "Chuyển trực tiếp số mũ γ sang cụm mới mà không chọn lại"],
            ["Kiểm chứng chéo Philly", "CatBoost-Tweedie đạt 12,76% / 20,17%, giữ 80,7% / 72,9% mức biết trước thật", "Quy trình bảo toàn đuôi khái quát hóa tốt khi huấn luyện lại tại cụm mới", "Chuyển nguyên mô hình không cần dữ liệu huấn luyện địa phương"],
            ["Cổng lọc lai", "Đưa bản lai Tweedie lên 47,23% (+2%); giữ 43,4 ± 4,9% (5 seed C4) tại 50% không dừng", "Cổng lọc tốp 10% chống mất ổn định trước việc không tạm dừng được", "Giữ nguyên ưu thế nếu chọn sai phân vị cổng trên dữ liệu mới"],
            ["Mô phỏng đo thử VIP 10% (Mô-đun A)", "Đo 9,75% việc giúp đạt 58,24% / 75,03% nội suy (43,45% / 52,91% khóa); ở +2% (2m–5m) vượt đo 100%", "Sàng lọc tốp 10% giảm lãng phí cho 90% đơn nhỏ nếu có tín hiệu đo", "Vượt đo 100% ở +5% nội suy hay hiệu quả bộ đo epoch ngoài mô phỏng"],
            ["Điều khiển PI (Mô-đun B)", "Tăng +13,79 đ% ở 80 nút; ở 32–40 nút JCT tăng +11,4–18,7% (vượt trần +6,4–13,7 đ%)", "Bù tốt khoảng trống ngân sách ở cụm tải nhẹ (80–96 nút)", "Vận hành an toàn ở cụm quá tải (s > 1,2) hay tải biến đổi ở 64n (tĩnh tốt hơn)"],
            ["Dữ liệu thô & gói VM (C5, D)", "Dẫn đầu trên Philly thô (11,02% / 19,51%); hơn +9,79 đ% ở +2% VM đầy đủ (đảo +5% trên lưới)", "Đưa việc về chịu tác động đồng thời từ khởi động VM, bậc VM và phụ phí GPU", "Mô hình hóa biến động giá Spot hoặc nhiễu mạng thực tế"],
            ["Mô-đun E (Hurdle + NVMe + Tương quan E2)", "Hurdle γ=1,35 đạt 61,60% (+5%); CV_thật = 0,179; đa GPU 33,9% kéo Star-Wait về 6,25% (BW vô hạn) và 4,68%–4,69% (10–40 Gbps)", "Xác nhận độ bền của cổng lọc lai (44,8%–60,9%) dưới nghẽn 10–40 Gbps", "Đồng bộ hoàn toàn việc đo epoch thật trên cụm Ray/K8s sống"],
            ["Mô-đun F, G (Thị trường Spot & Dị thể WAN)", "Spot+egress+thu hồi Spot 5%/h kéo Star-Wait còn 31,3%; Tweedie dẫn đầu 46,7% (+2%); Hetero-Aware khóa 63,1%–70,4%", "Dị thể WAN và giá Spot+egress làm đảo thứ hạng so với mô hình tĩnh", "Giá Spot đấu giá đa vùng đồng thời hoặc cấu trúc mạng liên vùng thật"],
            ["Mô-đun H, I (SLA, Guardrail PI, Drift & Lỗi)", "Vi phạm SLA về 0,00%; Guardrail PI 0/22 vượt trần (s tới 1,741); I2 giảm MAE mọi Q2–Q4; I3 chịu 3.966 restart", "Phanh hàng đợi nhân quả xử lý ổn định quá tải s > 1,4 trong mô phỏng", "Kết luận không vượt trần cục bộ trong cửa sổ 500 việc hay lỗi DAG phụ thuộc"],
            ["Mô-đun J (Pull-on-Free Migration)", "Helios 57,9% / 70,5% lý tưởng, 52,4% / 65,4% VM thực tế; Philly 26,4% / 28,2% (24,3% / 27,8% VM)", "Kéo việc về khi GPU trống vượt Star-Wait tại các mốc đối chứng +2% và +5% JCT", "Triển khai trên việc không hỗ trợ checkpoint-resume; cấu hình khóa +5% Philly vượt nhẹ trần"],
        ],
        caption="Bảng 4.15: Tổng hợp toàn bộ các phép kiểm tra từ Chương 2 đến Chương 4. Cột cuối nêu rõ những kết luận mà kết quả hiện tại chưa đủ cơ sở để khẳng định.",
        font_pt=8.7,
        col_widths_cm=[2.8, 4.5, 4.4, 4.3],
    )

    _add_subsection(doc, "4.7.2. Hướng dẫn lựa chọn thuật toán theo điều kiện vận hành")
    _add_para(doc, "Việc chọn chính sách bắt đầu từ ba câu hỏi: hệ thống có hỗ trợ lưu–phục hồi trạng thái không, có đọc được tiến độ chạy thử không, và chi phí chuyển việc giữa hai cụm lớn tới mức nào?")
    _add_bullet(doc, "Hạ tầng hỗ trợ lưu–phục hồi trạng thái (checkpoint-resume): ", "Ưu tiên Pull-on-Free + Tweedie (Mô-đun J) để đạt 52,4%–57,9% (+2%) và 65,4%–70,5% (+5%) trên Helios (24,3%–26,4% và 27,8%–28,2% trên Philly), không đứng chờ vòng hai và giữ vững 41,3% / 60,8% ngay cả khi 33,9% đa GPU không tạm dừng được.", numbered=True)
    _add_bullet(doc, "Nền tảng đọc được tiến độ chạy thử 1–2 phút đầu: ", "Bật đo thử chọn lọc cổng VIP 10% trên nền CatBoost-Tweedie để đạt 56,29%–75,03% trên Helios (36,30%–52,91% đã khóa) và 16,15%–26,92% trên Philly với 0 lần đưa việc về.", numbered=True)
    _add_bullet(doc, "Cụm vận hành ở dải tải rộng từ dư tải đến quá tải nặng (s tới 1,741): ", "Dùng Guardrail PI thay thế PI cũ để giữ tiết kiệm vùng 72–96 nút mà không vượt trần JCT ở vùng s > 1,4.", numbered=True)
    _add_bullet(doc, "Đám mây có giá Spot biến động, phí truyền ra hoặc nhiều việc đa GPU không tạm dừng được: ", "Dùng CatBoost-Tweedie (hoặc Price-Aware Tweedie) thay vì Star-Wait.", numbered=True)
    _add_bullet(doc, "Đám mây dị thể liên nút và nghẽn mạng WAN: ", "Dùng Hetero-Aware Tweedie dựa trên t_hat_j để nâng tiết kiệm cấu hình đã khóa thêm tới +41,5 đ%.", numbered=True)
    _add_bullet(doc, "Cần bảo vệ cam kết SLA việc ưu tiên và công bằng đa người dùng: ", "Bật SLA-Fair Tweedie để đưa vi phạm SLA về 0,00%.", numbered=True)
    _add_bullet(doc, "Tải hỗn hợp có ngân sách chờ chặt (+2%) và chỉ hỗ trợ cơ chế thăm dò khởi động lại: ", "Dùng cơ chế lai chọn lọc với Tweedie, kèm cập nhật huấn luyện trượt nhân quả định kỳ theo quý/tháng.", numbered=True)

    _add_subsection(doc, "4.7.3. Kiểm toán độc lập, giới hạn và hướng kiểm chứng tiếp theo")
    _add_para(
        doc,
        "Toàn bộ kết quả định lượng trong các bảng chính và mười mô-đun mở rộng (A–J) đã qua quy trình kiểm toán tái tính độc lập kết hợp bộ 24 kiểm thử đơn vị tự động (24/24 đạt, bao gồm kiểm thử nhân quả và rollback nguyên tử khi lỗi khôi phục) và kiểm toán mã nguồn/biên tập bằng Codex CLI: đợt A–D khớp tuyệt đối 348/348 ô bảng chính và 1.428/1.428 giá trị mở rộng dưới ngưỡng 10^-9; đợt E–J đã vá đồng bộ rò rỉ dung lượng WAN trong hetero_aware, đưa đoạn 15 phút đầu của Star-Wait vào hạch toán Spot/hạn mức/egress, bỏ cộng lặp thời gian WAN, sửa đơn giá khởi động lại sau lỗi nút, tách sạch tập hiệu chuẩn nội bộ 80/20 của Two-Stage Hurdle, siết hạn chờ hàng đợi trong Guardrail PI và kiểm thử nhân quả + hạch toán đầy đủ cho Pull-on-Free Migration cùng Adaptive Pull Gate. Một số giả định đơn giản hóa còn lại (cổng thu hồi vẫn kiểm tra thời lượng sống quá 15 phút, gián đoạn Spot mô hình hóa như phạt thời gian, trần SLA 1 phút áp cho ngân sách chờ mỗi lượt) được ghi nhận công khai là giới hạn.",
    )
    _add_para(
        doc,
        "Báo cáo cũng ghi nhận ba giới hạn biên cần kiểm chứng trên hạ tầng thực ở bước tiếp theo: (i) phép đo thật tại Mô-đun E1b dừng ở băng thông lưu đĩa write+fsync và độ dao động nhịp tính toán cục bộ, còn toàn bộ đánh giá lập lịch cụm (kể cả đo thử VIP 10% và Mô-đun J) là mô phỏng sự kiện rời rạc trên nhật ký lịch sử; (ii) phụ thuộc đồ thị công việc (DAG), gang scheduling đa nút cứng và phản ứng thích nghi hành vi người dùng khi đổi bộ lập lịch chưa có trong vết tải công khai; và (iii) bước tiếp theo là nhúng trực tiếp CatBoost-Tweedie, Guardrail PI, Hetero-Aware và Pull-on-Free vào bộ lập lịch thử nghiệm trên Kubernetes/Ray nối kết đám mây công cộng thật.",
    )

    # KET LUAN
    _add_chapter(doc, "Kết luận", numbered=False)
    for kpara in [
        "Báo cáo đã hoàn thành lộ trình nghiên cứu từ tái lập có đối chứng bài báo Starburst (USENIX ATC 2024) đến phân tích nguyên nhân gốc rễ và đề xuất giải pháp vận hành thực tế trên hai cụm GPU quy mô lớn. So với các mục tiêu ban đầu đặt ra ở phần Mở đầu, công việc đã đạt được bốn kết quả chính sau đây.",
        "Thứ nhất, quy trình tái lập giữ nguyên logic cốt lõi của bộ mô phỏng skyburst đã chạy đủ toàn bộ các lưới quét từ Hình 7 đến Hình 16 của bài báo gốc. Khi đối chiếu trực tiếp tọa độ nét vector trích xuất từ tệp PDF công bố, 10 trên 14 chuỗi đường cong đạt sai số hình học chuẩn hóa từ 0,00 đến không quá 9,10 × 10^-9, còn 4 chuỗi có sai lệch từ 2,98 × 10^-3 đến 8,63 × 10^-2 tại các điểm biên nhưng giữ nguyên bức tranh xu hướng, khẳng định độ tin cậy của môi trường thí nghiệm.",
        "Thứ hai, báo cáo đã giải mã được nghịch lý tại sao một bộ dự báo học máy đạt độ chính xác xếp hạng rất cao nhưng lại thất bại khi đưa vào bộ lập lịch. Trên 65.912 công việc GPU của Helios Venus, chỉ 10% công việc đắt nhất (xếp theo chi phí tài nguyên) đã quyết định tới 97,60% tổng chi phí mô hình hóa có trọng số trên tập kiểm tra (trong khi 10% công việc dài nhất chiếm 96,4% tổng GPU-giờ toàn tập). Hàm mục tiêu tối ưu sai số bình phương trên thang logarit nén trung bình thời lượng dự báo của nhóm 10% dài nhất xuống 11,5 lần, khiến tỷ lệ giữ chờ bị thu hẹp và mức tiết kiệm tụt xuống 40,52% (thấp hơn cả quy tắc không dự báo thời lượng là 48,69%). Việc chuyển sang hồi quy Tweedie hướng tới kỳ vọng có điều kiện E[t | x] kèm hiệu chỉnh lũy thừa đã khôi phục vùng đuôi để đạt trung bình thời lượng nhóm 10% dài nhất 521,4 phút và tỷ lệ tổng chi phí trọng số 1,107, qua đó nâng tiết kiệm lên 58,53%–62,24% trên Helios và dẫn đầu nhóm dự báo thực tế trên Microsoft Philly ở 12,76% và 20,17% (tại ngưỡng +2% và +5% JCT) mà không cần tạm dừng công việc nào.",
        "Thứ ba, khi phá bỏ giả định thu hồi miễn phí và 100% công việc lưu được trạng thái, cơ chế thu hồi truyền thống Star-Wait mất khả năng bám điểm biên nội suy +2% JCT ở mốc 75% công việc không tạm dừng được (0/5 hạt giống nội suy được; điểm lưới dưới trần còn trung bình 9,84%, rồi rơi về 0% ở mốc 100%) hoặc giảm mạnh khi phí đưa việc về tăng theo số GPU trên cụm quá tải (0,00% ở +2% JCT trên Helios 48 nút với mức phí nặng). Quy tắc chọn việc đáng giữ chờ tốp 10% khóa từ tập kiểm định giúp giải phóng hàng vạn công việc nhỏ ra khỏi hàng đợi ban đầu, giữ mức tiết kiệm ổn định quanh 43,4%–44,8% ở +2% JCT qua năm hạt giống ở các mốc trung gian 25%–75% (46,40% ở 0% và 45,88% ở 100%), đồng thời giúp kịch bản mô phỏng đo thử một epoch chọn lọc cho 9,75% việc nặng nhất đạt tiết kiệm ròng 58,24% và 75,03% theo biên nội suy (43,45% và 52,91% cấu hình đã khóa) sau khi khấu trừ 100% chi phí đo thử.",
        "Thứ tư, nhóm đã hoàn thiện hệ sinh thái mười mô-đun kiểm chứng mở rộng A–J nhằm kiểm tra toàn diện các giả định hệ thống thực tế. Trên dữ liệu thô lỗi/hủy (C5: 125.303 việc Helios, 111.639 việc Philly) và gói VM rời rạc kèm khởi động 2–5 phút (Mô-đun D), Star-Wait giảm tới 9,45 đ% về 34,17%. Mở rộng sang các mô-đun E–J kết hợp phép đo phần cứng thực tế (write+fsync = 1.007,9 MiB/s, step_CV = 0,179) cho thấy: Two-Stage Hurdle (γ = 1,35) đẩy biên +5% trên Helios lên 61,60%; khi 33,90% tác vụ đa GPU/đa nút không tạm dừng được, Star-Wait giảm còn 6,25% (băng thông vô hạn) và 4,68%–4,69% (10–40 Gbps) ở +2% JCT trong khi cơ chế lai Tweedie giữ 44,80%–44,98%; trước giá Spot biến động, nhà cung cấp thu hồi máy Spot 5%/giờ và phí truyền ra (Mô-đun F), CatBoost-Tweedie dẫn đầu ở 46,69% (+2%) / 59,94% (+5%) so với 31,28% / 43,08% của Star-Wait; Hetero-Aware Tweedie (Mô-đun G) đạt 70,39% ở cấu hình đã khóa +2% (WAN 10 Gbps, +41,51 đ% so với Tweedie thường); SLA-Fair Tweedie (Mô-đun H) đưa vi phạm SLA ưu tiên cao về 0,00% trên cả hai cụm; Guardrail PI (Mô-đun I) đạt 0/22 cấu hình vượt trần JCT trung bình kể cả tại s = 1,741 (32 nút Helios, hạ tăng JCT từ +18,71% xuống +1,59%); và Pull-on-Free + Tweedie (Mô-đun J, 100% nhân quả, lưu–phục hồi trạng thái) vượt Star-Wait tại các mốc đối chứng +2% và +5% JCT trên cả Helios (57,86% / 70,55% lý tưởng; 52,35% / 65,42% gói VM thực tế; 41,32% / 60,76% khi 33,9% đa GPU không tạm dừng) lẫn Philly (26,37% / 28,21% lý tưởng; 24,34% / 27,79% gói VM).",
        "Bên cạnh những kết quả trên, báo cáo vẫn ghi nhận rành mạch giới hạn phạm vi chứng minh: mặc dù tham số phần cứng (write+fsync, step_CV) đã được đo thực nghiệm tại chỗ, toàn bộ phép đánh giá lập lịch toàn cụm (kể cả độ nhạy đo thử VIP 10% dưới nhiễu Student-t và Mô-đun J) vẫn vận hành trên bộ mô phỏng sự kiện rời rạc dựa trên nhật ký lịch sử; đồng thời hành vi phụ thuộc đồ thị tác vụ (DAG) và phản ứng thích nghi dài hạn của người dùng khi thay đổi chính sách lập lịch vẫn cần được đo đạc trực tiếp trong bước triển khai trên cụm Kubernetes hoặc Ray nối kết đám mây công cộng thực tế.",
    ]:
        _add_para(doc, kpara)

    # PHU LUC (dat truoc Tai lieu tham khao theo UET)
    _add_chapter(doc, "Phụ lục A. Thông tin tái lập, kiểm thử tự động và thời lượng mô phỏng", numbered=False)
    _add_para(
        doc,
        "Phụ lục này tổng hợp thông số định danh của bộ mô phỏng nguyên bản skyburst, bản in PDF đối chiếu của bài báo gốc, thời lượng thực thi cho mười nhóm hình mô phỏng tái lập, phạm vi hai mươi ba kiểm thử đơn vị tự động và kết quả kiểm toán số liệu độc lập trong Bảng A.1.",
    )
    _add_uet_table(
        doc,
        ["Hạng mục", "Thông tin xác thực"],
        [
            ["Phiên bản simulator gốc (skyburst)", "Phiên bản công bố công khai kèm bài báo Starburst (USENIX ATC 2024), giữ nguyên trạng 100% logic lập lịch cốt lõi"],
            ["Tài liệu PDF đối chiếu", "Bản in chính thức kỷ yếu USENIX ATC 2024 của bài báo Starburst (dùng để trích xuất trực tiếp tọa độ đường cong vector)"],
            ["Thời lượng chạy tái lập Hình 7–16", "Hình 7 (Helios khoảng 3h06m, Philly 1h36m); Hình 8 (Philly 12h56m, Helios 4h28m); Hình 9 (6h40m); Hình 10 (2h47m + 6h13m); Hình 11–14 (1h18m–2h56m mỗi nhóm); Hình 15 (13h20m); Hình 16 (2h24m + 2h05m)"],
            ["Bộ kiểm thử đơn vị tự động (23/23 đạt)", "Nhóm 1: chống rò rỉ dữ liệu tương lai và đối chiếu tương đương từng bit với simulator gốc (7/7); Nhóm 2: cổng chi phí và phụ trội thu hồi thực tế (3/3); Nhóm 3: mô-đun A–D (6/6); Nhóm 4: mô-đun E–J gồm băng thông thu hồi, quota/Spot/egress, dị thể WAN, Guardrail PI, lỗi nút/straggler, công bằng SLA và nhân quả/hạch toán Pull-on-Free (7/7)"],
            ["Quy trình kiểm toán số liệu độc lập", "Tái tính tự động A–D (348/348 ô bảng chính; 1.428/1.428 ô mở rộng sai số < 10^-9) kết hợp kiểm toán mã nguồn, biên tập diễn đạt và đối chiếu số liệu E–J bằng Codex CLI và tập lệnh đối chiếu CSV/JSON"],
            ["Phạm vi mô-đun thực nghiệm mở rộng", "Tái lập Hình 7–16; dự báo bảo toàn đuôi, Two-Stage Hurdle và hiệu chỉnh lũy thừa; kiểm chứng chéo Microsoft Philly; lai chọn lọc và chịu tải thu hồi; mười mô-đun mở rộng A–J"],
        ],
        caption="Bảng A.1: Thông số kỹ thuật, kiểm thử tự động và thời lượng chạy tái lập mười nhóm thí nghiệm mô phỏng.",
        font_pt=10.2,
        col_widths_cm=[4.5, 11.5],
    )

    _add_chapter(doc, "Phụ lục B. Tổng hợp định lượng năm hướng thử nghiệm trước đó", numbered=False)
    _add_para(
        doc,
        "Bảng B.1 tóm tắt cơ chế thực nghiệm, kết quả định lượng và bài học cốt lõi từ năm hướng tiếp cận trí tuệ nhân tạo và tối ưu đám mây được khảo sát đối chứng trước khi chốt nhánh hồi quy bảo toàn đuôi và cơ chế lai có cổng chi phí trình bày ở Chương 3.",
    )
    _add_uet_table(
        doc,
        ["Hướng thử nghiệm", "Cơ chế thực nghiệm", "Kết quả định lượng và bài học cốt lõi"],
        [
            ["Học tăng cường chọn mức chờ", "Mạng RL (trạng thái 16–240 chiều) tự chọn mức chờ {0; 1; 5; 10; 15} phút", "Giảm tổng thời gian chờ (50,0 so với 459,6) nhưng tăng chờ lãng phí (45,0 so với 17,35 công việc-phút) và không rút ngắn thời gian hoàn tất lô (152,24 giờ); tín hiệu thưởng trễ theo cả phiên khiến RL khó vượt quy tắc giải tích đơn giản."],
            ["Học tăng cường đặt máy", "PPO chọn quy tắc đặt GPU trên 100.000 công việc", "Mô hình hội tụ về quy tắc đặt đầu tiên; bản chạy lâu (158,70 phút, chi phí 178.450 đơn vị chi phí mô phỏng) vẫn kém quy tắc chọn khe khít nhất (158,46 phút, 178.418 đơn vị); trung vị 27 ca chỉ giảm 0,03% chi phí."],
            ["Học bắt chước hành vi", "Bắt chước có điều kiện đặt hệ số α theo trạng thái", "Chính sách tự chọn α = 0 tới 83,35% số quyết định, đẩy hóa đơn đám mây tăng +135,7% so với Compute-Wait (49.192,3 so với 20.873,7 đơn vị chi phí mô phỏng)."],
            ["Tái sử dụng máy ảo đám mây", "Ghép nhiều công việc và giữ lại máy ảo thuê trên đám mây", "Mức tiết kiệm 9,1%–12,2% chủ yếu đến từ việc chọn đúng kích cỡ máy ảo thay cho gói cố định 8 GPU; phần ghép và tái sử dụng máy ảo chỉ đóng góp dưới 0,01%."],
            ["Gọi LLM chọn ngân sách chờ", "Dùng mô hình ngôn ngữ lớn chọn mức chờ trên 240 công việc", "Giảm nhẹ số việc lên đám mây (101 so với 117), nhưng chi phí đám mây (2.776,77 so với 2.771,87 đơn vị chi phí mô phỏng), JCT trung bình (59,04 so với 58,70 phút) và chờ ngoài đám mây (91,0 so với 4,43 phút) đều kém hơn quy tắc nhìn độ dài hàng đợi."],
        ],
        caption="Bảng B.1: Kết quả định lượng và bài học hệ thống từ năm hướng khảo sát trước khi đề xuất phương pháp chính.",
        font_pt=9.5,
        col_widths_cm=[3.2, 4.0, 8.8],
    )

    # TAI LIEU THAM KHAO
    _add_chapter(doc, "Tài liệu tham khảo", numbered=False)
    _add_para(doc, "Tiếng Anh", indent=False, bold_lead="")
    for ref in [
        "[1] Q. Hu, P. Sun, S. Yan, Y. Wen and T. Zhang, “Characterization and Prediction of Deep Learning Workloads in Large-Scale GPU Datacenters”, Proceedings of the International Conference for High Performance Computing, Networking, Storage and Analysis (SC'21), 2021.",
        "[2] M. Jeon, S. Venkataraman, A. Phanishayee, J. Qian, W. Xiao and F. Yang, “Analysis of Large-Scale Multi-Tenant GPU Clusters for DNN Training Workloads”, Proceedings of the 2019 USENIX Annual Technical Conference (USENIX ATC'19), 2019, pp. 947–960.",
        "[3] B. Jørgensen, “Exponential Dispersion Models”, Journal of the Royal Statistical Society: Series B (Methodological), Vol. 49, No. 2, 1987, pp. 127–145 (with discussion, pp. 145–162).",
        "[4] M. Luo, S. Zhuang, S. Vengadesan, R. Bhardwaj, J. Chang, E. Friedman, S. Shenker and I. Stoica, “Starburst: A Cost-aware Scheduler for Hybrid Cloud”, Proceedings of the 2024 USENIX Annual Technical Conference (USENIX ATC'24), 2024, pp. 37–57.",
        "[5] L. Prokhorenkova, G. Gusev, A. Vorobev, A. V. Dorogush and A. Gulin, “CatBoost: Unbiased Boosting with Categorical Features”, Advances in Neural Information Processing Systems (NeurIPS), Vol. 31, 2018.",
        "[6] Z. Yang, Z. Wu, M. Luo, W.-L. Chiang, R. Bhardwaj, W. Kwon, S. Zhuang, F. S. Luan, G. Mittal, S. Shenker and I. Stoica, “SkyPilot: An Intercloud Broker for Sky Computing”, Proceedings of the 20th USENIX Symposium on Networked Systems Design and Implementation (NSDI'23), 2023.",
    ]:
        _add_para(doc, ref, indent=False)

    DELIV_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX_PATH)
    print(f"Saved UET Word course report -> {DOCX_PATH}")


if __name__ == "__main__":
    main()
