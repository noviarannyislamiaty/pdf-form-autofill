import json

import pytest
import yaml

from conftest import ROOT
from pdfautofill import CLIENT_NAME
from pdfautofill.charts import validation_summary_chart
from pdfautofill.cli import main
from pdfautofill.filler import page_text


@pytest.fixture()
def data_csv(roster, tmp_path):
    p = tmp_path / "students.csv"
    roster.head(8).to_csv(p, index=False)
    return p


@pytest.fixture()
def mapping_file(enrollment_pdf, tmp_path):
    d = yaml.safe_load((ROOT / "config" / "enrollment_mapping.yaml").read_text())
    d["template"] = str(enrollment_pdf)
    p = tmp_path / "m.yaml"
    p.write_text(yaml.safe_dump(d))
    return p


def test_cli_fields(enrollment_pdf, capsys):
    assert main(["fields", str(enrollment_pdf)]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 15


def test_cli_automap(enrollment_pdf, data_csv, capsys):
    main(["automap", str(enrollment_pdf), str(data_csv)])
    out = yaml.safe_load(capsys.readouterr().out)
    assert out["fields"]["date_of_birth"]["column"] == "DOB"


def test_cli_validate(mapping_file, data_csv, tmp_path, capsys):
    main(["validate", str(mapping_file), str(data_csv), "--out", str(tmp_path / "v")])
    out = capsys.readouterr().out
    assert "row 4 [S1004] email: regex (error)" in out
    assert not (tmp_path / "v").exists()


def test_cli_fill(mapping_file, data_csv, tmp_path, capsys):
    main(["fill", str(mapping_file), str(data_csv), "--out", str(tmp_path / "f"), "--flatten"])
    assert len(list((tmp_path / "f" / "pdfs").glob("*.pdf"))) == 6  # rows 4 and 6 rejected
    assert (tmp_path / "f" / "enrollment_merged.pdf").exists()


def test_cli_overlay(letter_pdf, data_csv, tmp_path):
    d = yaml.safe_load((ROOT / "config" / "attendance_overlay.yaml").read_text())
    d["template"] = str(letter_pdf)
    lay = tmp_path / "o.yaml"
    lay.write_text(yaml.safe_dump(d))
    main(["overlay", str(lay), str(data_csv), "--out", str(tmp_path / "o")])
    files = sorted((tmp_path / "o").glob("*.pdf"))
    assert len(files) == 8 and "ATT-S1001" in page_text(files[0])


def test_chart_png(tmp_path):
    issues = [{"field": "email", "rule": "regex"}, {"field": "email", "rule": "required"},
              {"field": "phone", "rule": "transform"}]
    p = validation_summary_chart({"filled": 5, "rejected": 2}, issues, tmp_path / "c.png", "t")
    assert p.read_bytes()[:4] == b"\x89PNG" and p.stat().st_size > 10_000


def test_templates_are_marked_fictional(enrollment_pdf, certificate_pdf, letter_pdf):
    assert "(fictional)" in CLIENT_NAME
    for pdf in (enrollment_pdf, certificate_pdf, letter_pdf):
        assert "fictional" in page_text(pdf).lower()


def test_certificate_name_is_centred(certificate_pdf):
    import pymupdf
    doc = pymupdf.open(str(certificate_pdf))
    w = next(w for w in doc[0].widgets() if w.field_name == "recipient_name")
    assert doc.xref_get_key(w.xref, "Q") == ("int", "1")


def test_generated_data_is_deterministic():
    from generate_data import make_roster
    a, b = make_roster(), make_roster()
    assert a.equals(b) and len(a) == 60
