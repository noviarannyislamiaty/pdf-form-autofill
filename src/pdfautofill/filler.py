"""Fill AcroForm PDFs (pymupdf) and read values back (pypdf, an independent parser)."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Mapping

import pymupdf
from pypdf import PdfReader


class FillError(ValueError):
    pass


def _open(pdf: str | Path | bytes) -> pymupdf.Document:
    if isinstance(pdf, (bytes, bytearray)):
        return pymupdf.open(stream=bytes(pdf), filetype="pdf")
    return pymupdf.open(str(pdf))


def fill_pdf(template: str | Path | bytes, values: Mapping[str, Any], flatten: bool = False,
             strict: bool = True) -> bytes:
    """Fill ``values`` into the template and return the new PDF as bytes.

    * text / combo: string value
    * checkbox: truthy -> checked
    * radio: value must equal one widget's export state (e.g. "online")
    * ``flatten=True`` bakes the widgets into page content (no editable fields left)
    """
    doc = _open(template)
    try:
        seen: set[str] = set()
        radio_hits: dict[str, bool] = {}
        for page in doc:
            for w in page.widgets() or []:
                name = w.field_name
                if name not in values:
                    continue
                seen.add(name)
                v = values[name]
                t = w.field_type
                if t == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
                    w.field_value = w.on_state() if bool(v) else "Off"
                elif t == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON:
                    hit = v not in (None, "") and str(v) == w.on_state()
                    radio_hits[name] = radio_hits.get(name, False) or hit
                    w.field_value = bool(hit)
                elif t in (pymupdf.PDF_WIDGET_TYPE_COMBOBOX, pymupdf.PDF_WIDGET_TYPE_LISTBOX):
                    opts = [o if isinstance(o, str) else o[0] for o in (w.choice_values or [])]
                    sv = "" if v is None else str(v)
                    if strict and sv and sv not in opts:
                        raise FillError(f"{name}: {sv!r} not in options {opts}")
                    w.field_value = sv
                else:
                    w.field_value = "" if v is None else str(v)
                w.update()
        if strict:
            missing = set(values) - seen
            if missing:
                raise FillError(f"unknown PDF fields: {sorted(missing)}")
            bad = [n for n, ok in radio_hits.items() if not ok and values[n] not in (None, "")]
            if bad:
                raise FillError(f"radio value not among export states for {bad}")
        if flatten:
            doc.bake(annots=True, widgets=True)
        return doc.tobytes(garbage=3, deflate=True)
    finally:
        doc.close()


def read_values(pdf: str | Path | bytes) -> dict[str, Any]:
    """Read field values back with pypdf. Checkbox/radio states come back as
    their export name without the leading slash (e.g. "Yes", "Off", "online")."""
    reader = PdfReader(io.BytesIO(pdf) if isinstance(pdf, (bytes, bytearray)) else str(pdf))
    out: dict[str, Any] = {}
    for name, fld in (reader.get_fields() or {}).items():
        v = fld.get("/V")
        if v is None:
            out[name] = None
        else:
            s = str(v)
            out[name] = s[1:] if s.startswith("/") else s
    return out


def page_text(pdf: str | Path | bytes, page: int = 0) -> str:
    doc = _open(pdf)
    try:
        return doc[page].get_text()
    finally:
        doc.close()


def widget_count(pdf: str | Path | bytes) -> int:
    doc = _open(pdf)
    try:
        return sum(len(list(p.widgets() or [])) for p in doc)
    finally:
        doc.close()


def merge_pdfs(parts: list[bytes | str | Path]) -> bytes:
    out = pymupdf.open()
    try:
        for p in parts:
            src = _open(p)
            out.insert_pdf(src)
            src.close()
        return out.tobytes(garbage=3, deflate=True)
    finally:
        out.close()


def page_count(pdf: str | Path | bytes) -> int:
    doc = _open(pdf)
    try:
        return doc.page_count
    finally:
        doc.close()


def render_png(pdf: str | Path | bytes, out_path: str | Path, page: int = 0, dpi: int = 110) -> Path:
    doc = _open(pdf)
    try:
        pix = doc[page].get_pixmap(dpi=dpi)
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(out_path))
        return out_path
    finally:
        doc.close()


def expected_readback(value: Any, info) -> str:
    """What ``read_values`` should return for a value we filled."""
    if info is not None and info.type == "checkbox":
        return (info.on_state or "Yes") if bool(value) else "Off"
    if info is not None and info.type == "radio":
        return str(value) if value not in (None, "") else "Off"
    return "" if value is None else str(value)


def verify_filled(pdf: bytes | str | Path, values: Mapping[str, Any], pdf_fields: Mapping) -> list[str]:
    """Return a list of mismatches between ``values`` and what the PDF now contains."""
    got = read_values(pdf)
    problems = []
    for name, v in values.items():
        exp = expected_readback(v, pdf_fields.get(name))
        actual = got.get(name)
        actual = "" if actual is None else actual
        if exp == "Off" and actual in ("", "Off"):
            continue
        if actual != exp:
            problems.append(f"{name}: expected {exp!r}, got {actual!r}")
    return problems
