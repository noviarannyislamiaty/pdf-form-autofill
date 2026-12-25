import csv
import json

import pandas as pd
import pytest

from pdfautofill.batch import output_filename, run_batch
from pdfautofill.fields import discover_fields
from pdfautofill.filler import page_count, read_values, widget_count
from pdfautofill.io_utils import load_table
from pdfautofill.mapping import ConfigError, FieldSpec


@pytest.fixture(scope="module")
def enr_run(tmp_path_factory, enrollment_pdf, roster):
    from pdfautofill.mapping import MappingConfig
    from conftest import ROOT
    cfg = MappingConfig.load(ROOT / "config" / "enrollment_mapping.yaml")
    cfg.template = enrollment_pdf
    out = tmp_path_factory.mktemp("enr")
    return run_batch(cfg, roster, out), out


def test_counts(enr_run):
    res, _ = enr_run
    s = res.summary()
    assert (s["rows_considered"], s["filled"], s["rejected"]) == (60, 48, 12)
    assert (s["errors"], s["warnings"]) == (14, 2)


@pytest.mark.parametrize("row_number,field,rule", [
    (4, "email", "regex"), (6, "full_name", "required"), (9, "delivery_mode", "choice"),
    (12, "email", "regex"), (15, "phone", "transform"), (18, "consent_terms", "required"),
    (20, "email", "required"), (23, "date_of_birth", "transform"), (28, "course", "choice"),
    (31, "consent_terms", "type"), (37, "full_name", "max_length"), (41, "date_of_birth", "transform"),
])
def test_injected_problems_are_caught(enr_run, row_number, field, rule):
    res, _ = enr_run
    assert any(i.row_number == row_number and i.field == field and i.rule == rule for i in res.issues)
    assert res.manifest[row_number - 1]["status"] == "rejected"


def test_warning_rows_still_filled(enr_run):
    res, _ = enr_run
    for n in (45, 52):
        assert res.manifest[n - 1]["status"] == "filled" and res.manifest[n - 1]["warnings"] == 1


def test_files_written(enr_run):
    res, out = enr_run
    assert len(list((out / "pdfs").glob("*.pdf"))) == 48
    for name in ("manifest.csv", "validation_report.csv", "summary.json", "enrollment_merged.pdf"):
        assert (out / name).exists()
    assert page_count(out / "enrollment_merged.pdf") == 48


def test_manifest_csv(enr_run):
    _, out = enr_run
    rows = list(csv.DictReader(open(out / "manifest.csv")))
    assert len(rows) == 60
    assert rows[1]["output_file"] == "pdfs/enrollment_S1002_abernethy.pdf"
    assert len(rows[1]["sha256"]) == 16


def test_validation_report_csv(enr_run):
    _, out = enr_run
    rows = list(csv.DictReader(open(out / "validation_report.csv")))
    assert len(rows) == 16 and {"row_number", "field", "rule", "severity"} <= set(rows[0])


def test_summary_json(enr_run):
    _, out = enr_run
    s = json.loads((out / "summary.json").read_text())
    assert s["issues_by_field"]["email"] == 5


def test_filled_pdf_content(enr_run):
    _, out = enr_run
    v = read_values(out / "pdfs" / "enrollment_S1002_abernethy.pdf")
    assert v["full_name"] == "Bodhi Abernethy" and v["delivery_mode"] == "onsite"


def test_certificate_filter_and_flatten(cert_cfg, roster, tmp_path):
    res = run_batch(cert_cfg, roster, tmp_path)
    s = res.summary()
    assert s["filled"] + s["skipped_by_filter"] == 60
    assert s["filled"] == int((roster["Status"] == "completed").sum())
    f = next((tmp_path / "pdfs").glob("*.pdf"))
    assert widget_count(f) == 0


def test_flatten_override(enr_cfg, roster, tmp_path):
    res = run_batch(enr_cfg, roster.head(3), tmp_path, flatten=True, merge=False)
    assert res.merged_path is None
    assert all(widget_count(p) == 0 for p in (tmp_path / "pdfs").glob("*.pdf"))


def test_dry_run_writes_nothing(enr_cfg, roster, tmp_path):
    res = run_batch(enr_cfg, roster.head(5), tmp_path / "x", write_files=False)
    assert res.filled == 4 and res.rejected == 1 and not (tmp_path / "x").exists()  # row 4: bad email


def test_bad_config_raises(enr_cfg, roster, tmp_path):
    enr_cfg.fields["ghost"] = FieldSpec("ghost", column="Notes")
    with pytest.raises(ConfigError):
        run_batch(enr_cfg, roster, tmp_path)


def test_output_filename_dedup_and_suffix():
    used = set()
    row = {"student_id": "S1", "last_name": "O'Neil Smith"}
    assert output_filename("{student_id}_{last_name|slug}", row, 1, used) == "S1_o-neil-smith.pdf"
    assert output_filename("{student_id}_{last_name|slug}.pdf", row, 2, used) == "S1_o-neil-smith_2.pdf"
    assert output_filename("{row_number}.pdf", row, 7, used) == "0007.pdf"
    assert output_filename("a/b.pdf", row, 8, used) == "a-b.pdf"


def test_load_csv_keeps_leading_zeros(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("Postcode,Fee\n01234,10\n")
    df = load_table(p)
    assert df.loc[0, "Postcode"] == "01234"


def test_load_excel(tmp_path, roster):
    pytest.importorskip("openpyxl")
    p = tmp_path / "d.xlsx"
    roster.head(4).to_excel(p, index=False)
    df = load_table(p)
    assert list(df.columns) == list(roster.columns) and len(df) == 4


def test_unsupported_input(tmp_path):
    with pytest.raises(ValueError):
        load_table(tmp_path / "x.json")
