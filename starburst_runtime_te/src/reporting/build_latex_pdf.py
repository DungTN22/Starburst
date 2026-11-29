"""Compile modular VNU-UET LaTeX report (deliverables/report_uet/main.tex) via xelatex and export PDF + PNG previews."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import DELIVERABLES_DIR as DELIV_DIR, PROJECT_ROOT as BASE_DIR, REPORT_UET_DIR as UET_DIR  # noqa: E402
MAIN_TEX = UET_DIR / "main.tex"
COMPILED_PDF = UET_DIR / "main.pdf"
TARGET_PDF = DELIV_DIR / "Bao_cao_Starburst_Tai_lap_va_Cai_tien.pdf"
PREVIEW_DIR = DELIV_DIR / "pdf_preview"


def main() -> None:
    if not MAIN_TEX.exists():
        raise FileNotFoundError(f"Missing modular UET LaTeX entrypoint: {MAIN_TEX}")

    for pass_idx in (1, 2, 3):
        proc = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", MAIN_TEX.name],
            cwd=str(UET_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            print(proc.stdout[-3000:])
            print(proc.stderr[-1200:])
            raise RuntimeError(f"xelatex failed on pass {pass_idx}")

    shutil.copy2(COMPILED_PDF, TARGET_PDF)

    import fitz

    doc = fitz.open(TARGET_PDF)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in PREVIEW_DIR.glob("page_*.png"):
        old_png.unlink()
    for page_idx in range(len(doc)):
        pix = doc[page_idx].get_pixmap(dpi=135)
        pix.save(PREVIEW_DIR / f"page_{page_idx + 1:02d}.png")
    print(f"Compiled PDF ({len(doc)} pages) -> {TARGET_PDF}")

    # Clean up LaTeX auxiliary files inside report_uet
    for ext in (".aux", ".log", ".out", ".toc", ".lof", ".lot"):
        aux = UET_DIR / f"main{ext}"
        if aux.exists():
            aux.unlink()
    if COMPILED_PDF.exists():
        COMPILED_PDF.unlink()


if __name__ == "__main__":
    main()
