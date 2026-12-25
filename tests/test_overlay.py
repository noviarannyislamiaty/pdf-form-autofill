import pymupdf
import pytest

from conftest import ROOT
from pdfautofill.filler import page_text, widget_count
from pdfautofill.overlay import OverlaySlot, fit_font_size, load_layout, overlay_text


@pytest.fixture()
def layout(letter_pdf):
    lay = load_layout(ROOT / "config" / "attendance_overlay.yaml")
    lay["template"] = letter_pdf
    return lay


def test_layout_loaded(layout):
    assert [s.name for s in layout["slots"]] == ["recipient", "letter_date", "course", "attendance", "reference"]


def test_overlay_writes_text(layout, good_row):
    res = overlay_text(layout["template"], layout["slots"], good_row)
    text = page_text(res.pdf)
    for expected in ("Bodhi Abernethy", "08 February 2027", "Python Foundations", "ATT-S1002",
                     f"{good_row['Attendance %']} % of scheduled sessions"):
        assert expected in text
    assert res.problems == []
    assert widget_count(res.pdf) == 0


def test_overlay_position(layout, good_row):
    res = overlay_text(layout["template"], layout["slots"], good_row)
    doc = pymupdf.open(stream=res.pdf, filetype="pdf")
    hits = doc[0].search_for("Bodhi Abernethy")
    assert hits and abs(hits[0].x0 - 145) < 2 and abs(hits[0].y1 - 137) < 5


def test_overlay_does_not_touch_template(layout, good_row, letter_pdf):
    before = letter_pdf.read_bytes()
    overlay_text(layout["template"], layout["slots"], good_row)
    assert letter_pdf.read_bytes() == before
    assert "Bodhi" not in page_text(letter_pdf)


@pytest.mark.parametrize("text,fits", [("short", True), ("x" * 60, True), ("W" * 200, False)])
def test_fit_font_size(text, fits):
    slot = OverlaySlot("a", 0, 0, font_size=11, min_font_size=7, max_width=370)
    size, ok = fit_font_size(text, slot)
    assert ok is fits and 7 <= size <= 11


def test_shrinks_before_giving_up():
    slot = OverlaySlot("a", 0, 0, font_size=12, min_font_size=6, max_width=100)
    size, ok = fit_font_size("abcdefghijklmnopqrstu", slot)
    assert ok and size < 12


def test_too_wide_reported(letter_pdf):
    slot = OverlaySlot("a", 100, 100, column="v", max_width=50)
    res = overlay_text(letter_pdf, [slot], {"v": "a very long piece of text indeed"})
    assert res.problems and not res.placed["a"]["fits"]


def test_missing_page_reported(letter_pdf):
    res = overlay_text(letter_pdf, [OverlaySlot("a", 10, 10, page=3, column="v")], {"v": "x"})
    assert "page 3" in res.problems[0]


def test_overlay_from_bytes(letter_pdf):
    res = overlay_text(letter_pdf.read_bytes(), [OverlaySlot("a", 100, 100, column="v")], {"v": "Hello"})
    assert "Hello" in page_text(res.pdf)
