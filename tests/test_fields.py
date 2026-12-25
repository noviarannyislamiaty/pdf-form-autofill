import pytest

from pdfautofill.fields import FieldInfo, discover_fields, has_form
from pdfautofill.templates import COURSES, DELIVERY_MODES, GRADES


def test_enrollment_field_count(enr_fields):
    assert len(enr_fields) == 15


@pytest.mark.parametrize("name,ftype", [
    ("student_id", "text"), ("full_name", "text"), ("date_of_birth", "text"), ("email", "text"),
    ("phone", "text"), ("address", "text"), ("course", "combo"), ("start_date", "text"),
    ("fee_due", "text"), ("delivery_mode", "radio"), ("consent_terms", "checkbox"),
    ("consent_marketing", "checkbox"), ("needs_accessibility", "checkbox"), ("is_adult", "checkbox"),
    ("notes", "text"),
])
def test_field_types(enr_fields, name, ftype):
    assert enr_fields[name].type == ftype


def test_combo_options(enr_fields):
    assert enr_fields["course"].options == COURSES


def test_radio_group_merged(enr_fields):
    assert enr_fields["delivery_mode"].options == DELIVERY_MODES


def test_checkbox_on_state(enr_fields):
    assert enr_fields["consent_terms"].on_state == "Yes"


def test_multiline_flags(enr_fields):
    assert enr_fields["address"].multiline and enr_fields["notes"].multiline
    assert not enr_fields["full_name"].multiline


def test_maxlen_read(enr_fields):
    assert enr_fields["full_name"].max_len == 40
    assert enr_fields["date_of_birth"].max_len == 10


def test_visual_capacity_email(enr_fields):
    # 270pt wide, 10pt font -> floor(266 / 5.2) = 51 characters
    assert enr_fields["email"].visual_capacity == 51
    assert enr_fields["email"].effective_max_len == 51


def test_multiline_capacity_bigger_than_single_line(enr_fields):
    a = enr_fields["address"]
    assert a.visual_capacity > FieldInfo("x", "text", 0, (0, 0, 1, 1), a.width, a.height, a.font_size).visual_capacity


def test_non_text_has_no_capacity(enr_fields):
    assert enr_fields["consent_terms"].visual_capacity is None


def test_certificate_fields(certificate_pdf):
    f = discover_fields(certificate_pdf)
    assert set(f) == {"recipient_name", "course_title", "completion_date", "hours", "certificate_no",
                      "grade", "signatory"}
    assert f["grade"].options == GRADES


def test_discover_from_bytes(enrollment_pdf):
    assert len(discover_fields(enrollment_pdf.read_bytes())) == 15


def test_plain_letter_has_no_form(letter_pdf, enrollment_pdf):
    assert not has_form(letter_pdf)
    assert has_form(enrollment_pdf)


def test_to_dict_keys(enr_fields):
    d = enr_fields["email"].to_dict()
    assert {"name", "type", "rect", "visual_capacity", "effective_max_len"} <= set(d)
