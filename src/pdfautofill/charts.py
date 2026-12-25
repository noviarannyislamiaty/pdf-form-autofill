"""Matplotlib charts for the demo (Agg backend, static PNG)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TEXT = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]


def validation_summary_chart(summary: dict, issues: list[dict], out_path: str | Path, title: str) -> Path:
    """Left: rows filled vs rejected. Right: issues per field, stacked by rule."""
    rules = sorted({i["rule"] for i in issues})
    fields = sorted({i["field"] for i in issues}, key=lambda f: sum(1 for i in issues if i["field"] == f))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.8), gridspec_kw={"width_ratios": [1, 2.3]})
    fig.patch.set_facecolor("white")

    labels = ["Filled", "Rejected"]
    vals = [summary["filled"], summary["rejected"]]
    bars = ax1.bar(labels, vals, color=[SERIES[0], SERIES[1]], width=0.55, edgecolor="white", linewidth=2)
    for b, v in zip(bars, vals):
        ax1.text(b.get_x() + b.get_width() / 2, v + max(vals) * 0.02, str(v), ha="center", va="bottom",
                 color=TEXT, fontsize=11)
    ax1.set_title("Rows processed", color=TEXT, fontsize=12, loc="left")
    ax1.set_ylim(0, max(vals) * 1.18 if max(vals) else 1)

    left = [0] * len(fields)
    for k, rule in enumerate(rules):
        counts = [sum(1 for i in issues if i["field"] == f and i["rule"] == rule) for f in fields]
        ax2.barh(fields, counts, left=left, color=SERIES[k % len(SERIES)], label=rule, height=0.6,
                 edgecolor="white", linewidth=2)
        left = [a + b for a, b in zip(left, counts)]
    for y, total in enumerate(left):
        ax2.text(total + 0.1, y, str(total), va="center", color=TEXT, fontsize=10)
    ax2.set_title("Validation issues by field and rule", color=TEXT, fontsize=12, loc="left")
    ax2.set_xlabel("Issue count", color=MUTED)
    ax2.legend(frameon=False, fontsize=9, loc="lower right")
    ax2.set_xlim(0, (max(left) if left else 1) * 1.15 + 0.5)

    for ax in (ax1, ax2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
        ax.tick_params(colors=MUTED)
        ax.grid(axis="x" if ax is ax2 else "y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
    fig.suptitle(title, color=TEXT, fontsize=13, x=0.01, ha="left")
    fig.tight_layout()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=130)
    plt.close(fig)
    return out_path
