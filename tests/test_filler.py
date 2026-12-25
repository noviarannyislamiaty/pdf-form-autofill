import pytest

from pdfautofill.filler import (FillError, expected_readback, fill_pdf, merge_pdfs, page_count, page_text,
                                read_values, render_png, verify_filled, widget_count)
from pdfautofill.validation import process_row

BASE = {"student_id": "S1234", "full_name": "Ada Lovelace", "course": "SQL for Analysts",
        "delivery_mode": "hybrid", "consent_terms": True, "consent_marketing": False,
        "notes": "line one\nline two"}


@pytest.fixture(scope="module")
def filled(enrollment_pdf):
    return fill_pdf(enrollment_pdf, BASE)


@pytest.mark.parametrize("field,expected", [
    ("student_id", "S1234"), ("full_name", "Ada Lovelace"), ("course", "SQL for Analysts"),
    ("delivery_mode", "hybrid"), ("consent_terms", "Yes"), ("consent_marketing", "Off"),
    ("notes", "line one\nline two"),
])
def test_read_back_with_pypdf(filled, field, expected):
    assert read_values(filled)[field] == expected


def test_unfilled_fields_stay_empty(filled):
    v = read_values(filled)
    assert v["email"] in (None, "")


@pytest.mark.parametrize("mode", ["online", "onsite", "hybrid"])
def test_each_radio_option(enrollment_pdf, mode):
    assert read_values(fill_pdf(enrollment_pdf, {"delivery_mode": mode}))["delivery_mode"] == mode


def test_radio_bad_value(enrollment_pdf):
    with pytest.raises(FillError):
        fill_pdf(enrollment_pdf, {"delivery_mode": "teleport"})


def test_combo_bad_value(enrollment_pdf):
    with pytest.raises(FillError):
        fill_pdf(enrollment_pdf, {"course": "Knitting"})


def test_unknown_field_strict(enrollment_pdf):
    with pytest.raises(FillError):
        fill_pdf(enrollment_pdf, {"ghost": "x"})


def test_unknown_field_lenient(enrollment_pdf):
    pdf = fill_pdf(enrollment_pdf, {"ghost": "x", "full_name": "B"}, strict=False)
    assert read_values(pdf)["full_name"] == "B"


def test_flatten_removes_widgets_keeps_text(enrollment_pdf):
    pdf = fill_pdf(enrollment_pdf, BASE, flatten=True)
    assert widget_count(pdf) == 0
    text = page_text(pdf)
    assert "Ada Lovelace" in text and "SQL for Analysts" in text


def test_not_flattened_keeps_widgets(filled):
    assert widget_count(filled) == 17  # 15 fields, radio group has 3 widgets


def test_template_unchanged(enrollment_pdf, filled):
    assert read_values(enrollment_pdf)["full_name"] in (None, "")


def test_merge(filled):
    merged = merge_pdfs([filled, filled, filled])
    assert page_count(merged) == 3


def test_render_png(filled, tmp_path):
    out = render_png(filled, tmp_path / "p.png", dpi=40)
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_verify_filled_detects_mismatch(filled, enr_fields):
    assert verify_filled(filled, BASE, enr_fields) == []
    bad = dict(BASE, full_name="Someone Else")
    assert verify_filled(filled, bad, enr_fields) == ["full_name: expected 'Someone Else', got 'Ada Lovelace'"]


def test_expected_readback(enr_fields):
    assert expected_readback(True, enr_fields["consent_terms"]) == "Yes"
    assert expected_readback(False, enr_fields["consent_terms"]) == "Off"
    assert expected_readback("online", enr_fields["delivery_mode"]) == "online"
    assert expected_readback(None, enr_fields["email"]) == ""


def test_full_row_round_trip(enr_cfg, enr_fields, good_row, enrollment_pdf):
    values, _ = process_row(enr_cfg, good_row, enr_fields, 1)
    pdf = fill_pdf(enrollment_pdf, values)
    assert verify_filled(pdf, values, enr_fields) == []
    assert read_values(pdf)["fee_due"] == "$510.00"


def test_unicode_latin1_text(enrollment_pdf):
    pdf = fill_pdf(enrollment_pdf, {"full_name": "Zoë Ångström"})
    assert read_values(pdf)["full_name"] == "Zoë Ångström"
