"""Small dependency-free checks for comparable Matplotlib plot areas."""
import json
from pathlib import Path


def require_matplotlib_panel_alignment(fig, json_out, strict=True, tolerance_pt=1.5):
    """Check equal plot areas and common row/column boundaries after layout.

    This is a geometry check, not a statistical or full text-collision audit.
    """
    fig.canvas.draw()
    axes = [ax for ax in fig.axes if ax.get_visible()]
    width, height = fig.get_size_inches() * 72
    boxes = [[ax.get_position().x0 * width, ax.get_position().y0 * height,
              ax.get_position().x1 * width, ax.get_position().y1 * height]
             for ax in axes]
    failures = []
    for i, a in enumerate(boxes):
        for j, b in enumerate(boxes[i + 1:], i + 1):
            same_row = abs((a[1] + a[3]) - (b[1] + b[3])) < 2 * tolerance_pt
            same_col = abs((a[0] + a[2]) - (b[0] + b[2])) < 2 * tolerance_pt
            if same_row:
                delta = max(abs(a[1]-b[1]), abs(a[3]-b[3]), abs((a[2]-a[0])-(b[2]-b[0])))
                if delta > tolerance_pt: failures.append([i, j, 'row', delta])
            if same_col:
                delta = max(abs(a[0]-b[0]), abs(a[2]-b[2]), abs((a[3]-a[1])-(b[3]-b[1])))
                if delta > tolerance_pt: failures.append([i, j, 'column', delta])
    report = dict(status='FAIL' if failures else 'PASS', axes_pdf_points=boxes,
                  tolerance_pt=tolerance_pt, failures=failures,
                  scope='Comparable rectangular plot areas; no text-collision guarantee')
    path = Path(json_out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding='utf8')
    if strict and failures:
        raise ValueError(f'Panel alignment failed: {failures}')
    return report
