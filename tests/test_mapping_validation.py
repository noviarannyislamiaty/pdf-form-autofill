import pytest

from pdfautofill.mapping import ConfigError, FieldSpec, MappingConfig
from pdfautofill.validation import has_errors, process_row, resolve_value, validate_value


def test_load_enrollment_config(enr_cfg):
    assert enr_cfg.name == "enrollment"
    assert enr_cfg.key_column == "Student ID"
    assert len(enr_cfg.fields) == 15


def test_config_matches_pdf(enr_cfg, enr_fields):
    assert enr_cfg.check_against(enr_fields) == []


def test_check_against_reports_unknown(enr_cfg, enr_fields):
    enr_cfg.fields["ghost"] = FieldSpec(name="ghost", column="x")
    assert enr_cfg.check_against(enr_fields) == ["mapping refers to unknown PDF field 'ghost'"]


def test_shorthand_column_spec():
    s = FieldSpec.from_dict("email", "E-mail Address")
    assert s.column == "E-mail Address"


def test_none_spec_uses_field_name():
    assert FieldSpec.from_dict("notes", None).column == "notes"


@pytest.mark.parametrize("bad", [
    {"column": "a", "expr": "1"},
    {"colum": "typo"},
    {"column": "a", "transforms": "upper"},
    42,
])
def test_bad_field_specs(bad):
    with pytest.raises(ConfigError):
        FieldSpec.from_dict("x", bad)


@pytest.mark.parametrize("bad", [{}, {"template": "a.pdf"}, {"fields": {"a": "b"}}, []])
def test_bad_configs(bad):
    with pytest.raises(ConfigError):
        MappingConfig.from_dict(bad)


def test_relative_template_resolved(tmp_path):
    cfg = MappingConfig.from_dict({"template": "t.pdf", "fields": {"a": "b"}}, base_dir=tmp_path)
    assert cfg.template == (tmp_path / "t.pdf").resolve()


def test_good_row_has_no_errors(enr_cfg, enr_fields, good_row):
    values, issues = process_row(enr_cfg, good_row, enr_fields, 2)
    assert not has_errors(issues)
    assert values["full_name"] == "Bodhi Abernethy"
    assert values["phone"] == "(555) 921-8614"
    assert values["fee_due"] == "$510.00"           # 600 with 15% discount
    assert values["delivery_mode"] == "onsite"     # "On-site" mapped
    assert values["consent_terms"] is True
    assert values["is_adult"] is True
    assert values["address"].count("\n") == 2


@pytest.mark.parametrize("col,val,field,rule", [
    ("E-mail Address", "not-an-email", "email", "regex"),
    ("E-mail Address", "", "email", "required"),
    ("Course", "Underwater Welding", "course", "choice"),
    ("Mode", "teleport", "delivery_mode", "choice"),
    ("Mobile No", "123", "phone", "transform"),
    ("DOB", "99/99/9999", "date_of_birth", "transform"),
    ("Terms Accepted", "no", "consent_terms", "required"),
    ("Terms Accepted", "perhaps", "consent_terms", "type"),
    ("Student ID", "X12", "student_id", "regex"),
    ("First Name", "A" * 45, "full_name", "max_length"),
    ("Start", "", "start_date", "required"),
])
def test_row_errors(enr_cfg, enr_fields, good_row, col, val, field, rule):
    row = dict(good_row, **{col: val})
    _, issues = process_row(enr_cfg, row, enr_fields, 7)
    hits = [i for i in issues if i.field == field and i.rule == rule]
    assert hits and hits[0].severity == "error" and hits[0].row_number == 7
    assert hits[0].row_key == row["Student ID"]


def test_width_warning_is_not_blocking(enr_cfg, enr_fields, good_row):
    row = dict(good_row, **{"E-mail Address": "a" * 45 + "@example.org"})
    _, issues = process_row(enr_cfg, row, enr_fields, 1)
    assert [i.rule for i in issues] == ["field_width"]
    assert not has_errors(issues)


def test_choice_case_insensitive_fix(enr_cfg, enr_fields, good_row):
    values, issues = process_row(enr_cfg, dict(good_row, Course="sql for analysts"), enr_fields, 1)
    assert values["course"] == "SQL for Analysts" and not issues


def test_under_18_unticks_adult_box(enr_cfg, enr_fields, good_row):
    values, issues = process_row(enr_cfg, dict(good_row, DOB="2012-06-01"), enr_fields, 1)
    assert values["is_adult"] is False and not has_errors(issues)


def test_missing_column(enr_cfg, enr_fields, good_row):
    row = {k: v for k, v in good_row.items() if k != "Mobile No"}
    _, issues = process_row(enr_cfg, row, enr_fields, 1)
    assert any(i.rule == "missing_column" and i.field == "phone" for i in issues)


def test_column_lookup_is_normalised():
    assert resolve_value(FieldSpec("a", column="e_mail_address"), {"E-mail Address": "x@y.io"}) == "x@y.io"


def test_constant_and_default():
    assert resolve_value(FieldSpec("a", value="Course Office"), {}) == "Course Office"
    assert resolve_value(FieldSpec("a", column="c", default="n/a"), {"c": ""}) == "n/a"


def test_explicit_max_len_and_choices():
    spec = FieldSpec("x", max_len=3, choices=["ab", "abcd"])
    _, issues = validate_value(spec, "abcd", None, 1, "k")
    assert {i.rule for i in issues} == {"max_length"}
    _, issues = validate_value(spec, "zz", None, 1, "k")
    assert {i.rule for i in issues} == {"choice"}
