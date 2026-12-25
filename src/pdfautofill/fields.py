"""Discover AcroForm fields and estimate how much text each one can hold."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pymupdf

# Average glyph width of Helvetica as a fraction of the font size (measured over
# mixed-case English text); used to turn a field's width into a character budget.
AVG_CHAR_EM = 0.52
FIELD_PADDING = 4.0

TYPE_MAP = {
    "Text": "text",
    "CheckBox": "checkbox",
    "RadioButton": "radio",
    "ComboBox": "combo",
    "ListBox": "list",
    "PushButton": "button",
    "Signature": "signature",
}


@dataclass
class FieldInfo:
    name: str
    type: str
    page: int
    rect: tuple[float, float, float, float]
    width: float
    height: float
    font_size: float = 0.0
    max_len: int | None = None
    multiline: bool = False
    options: list[str] = field(default_factory=list)
    on_state: str | None = None

    @property
    def visual_capacity(self) -> int | None:
        """Approximate number of characters that fit visibly in the widget."""
        if self.type != "text":
            return None
        fs = self.font_size or 10.0
        per_line = max(1, math.floor((self.width - FIELD_PADDING) / (fs * AVG_CHAR_EM)))
        if self.multiline:
            lines = max(1, math.floor((self.height - FIELD_PADDING) / (fs * 1.2)))
            return per_line * lines
        return per_line

    @property
    def effective_max_len(self) -> int | None:
        caps = [v for v in (self.max_len, self.visual_capacity) if v]
        return min(caps) if caps else None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["visual_capacity"] = self.visual_capacity
        d["effective_max_len"] = self.effective_max_len
        return d


def discover_fields(pdf: str | Path | bytes) -> dict[str, FieldInfo]:
    """Return {field_name: FieldInfo}. Radio widgets are merged into one group."""
    doc = pymupdf.open(stream=pdf, filetype="pdf") if isinstance(pdf, (bytes, bytearray)) else pymupdf.open(str(pdf))
    found: dict[str, FieldInfo] = {}
    try:
        for pno, page in enumerate(doc):
            for w in page.widgets() or []:
                ftype = TYPE_MAP.get(w.field_type_string, w.field_type_string.lower())
                r = w.rect
                if ftype == "radio" and w.field_name in found:
                    state = w.on_state()
                    if state and state not in found[w.field_name].options:
                        found[w.field_name].options.append(state)
                    continue
                info = FieldInfo(
                    name=w.field_name,
                    type=ftype,
                    page=pno,
                    rect=(round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)),
                    width=round(r.width, 2),
                    height=round(r.height, 2),
                    font_size=float(w.text_fontsize or 0),
                    max_len=int(w.text_maxlen) if ftype == "text" and w.text_maxlen else None,
                    multiline=bool(ftype == "text" and (w.field_flags & pymupdf.PDF_TX_FIELD_IS_MULTILINE)),
                )
                if ftype in ("combo", "list"):
                    info.options = [o if isinstance(o, str) else o[0] for o in (w.choice_values or [])]
                elif ftype in ("radio", "checkbox"):
                    st = w.on_state()
                    info.on_state = st if ftype == "checkbox" else None
                    if ftype == "radio" and st:
                        info.options.append(st)
                found[w.field_name] = info
    finally:
        doc.close()
    return found


def has_form(pdf: str | Path | bytes) -> bool:
    return bool(discover_fields(pdf))
