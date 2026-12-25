"""Overlay mode for PDFs WITHOUT form fields: draw text at configured coordinates.

Coordinates are PDF points measured from the TOP-LEFT of the page (pymupdf
convention), which matches what you read off a rendered page at 72 dpi.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import pymupdf
import yaml

from .expressions import render_template
from .transforms import apply_transforms


@dataclass
class OverlaySlot:
    name: str
    x: float
    y: float
    page: int = 0
    font_size: float = 11.0
    min_font_size: float = 7.0
    max_width: float | None = None
    font: str = "helv"
    template: str | None = None
    column: str | None = None
    transforms: list | None = None
    color: tuple[float, float, float] = (0.05, 0.2, 0.45)


@dataclass
class OverlayResult:
    pdf: bytes
    placed: dict[str, dict]
    problems: list[str]


def load_layout(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    base = Path(path).parent
    tpl = Path(data["template"])
    data["template"] = tpl if tpl.is_absolute() else (base / tpl).resolve()
    data["slots"] = [OverlaySlot(name=k, **v) for k, v in data["slots"].items()]
    return data


def fit_font_size(text: str, slot: OverlaySlot) -> tuple[float, bool]:
    """Shrink font until the text fits ``max_width``. Returns (size, fits)."""
    if not slot.max_width:
        return slot.font_size, True
    size = slot.font_size
    while size >= slot.min_font_size:
        if pymupdf.get_text_length(text, fontname=slot.font, fontsize=size) <= slot.max_width:
            return size, True
        size = round(size - 0.5, 2)
    return slot.min_font_size, False


def overlay_text(template: str | Path | bytes, slots: list[OverlaySlot], row: Mapping[str, Any]) -> OverlayResult:
    doc = pymupdf.open(stream=template, filetype="pdf") if isinstance(template, (bytes, bytearray)) \
        else pymupdf.open(str(template))
    placed: dict[str, dict] = {}
    problems: list[str] = []
    try:
        for slot in slots:
            if slot.template is not None:
                text = render_template(slot.template, row)
            else:
                text = row.get(slot.column or slot.name, "")
            text = str(apply_transforms(text, slot.transforms) or "")
            if slot.page >= doc.page_count:
                problems.append(f"{slot.name}: page {slot.page} does not exist")
                continue
            size, fits = fit_font_size(text, slot)
            if not fits:
                problems.append(f"{slot.name}: text too wide even at {slot.min_font_size}pt")
            doc[slot.page].insert_text((slot.x, slot.y), text, fontname=slot.font, fontsize=size,
                                       color=slot.color)
            placed[slot.name] = {"text": text, "font_size": size, "fits": fits}
        return OverlayResult(doc.tobytes(garbage=3, deflate=True), placed, problems)
    finally:
        doc.close()
