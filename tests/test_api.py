import pytest
from fastapi.testclient import TestClient

from pdfautofill.api import create_app
from pdfautofill.filler import read_values, widget_count


@pytest.fixture()
def client(enr_cfg):
    return TestClient(create_app(enr_cfg))


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["fields"] == 15


def test_fields(client):
    r = client.get("/fields")
    names = {f["name"] for f in r.json()}
    assert "delivery_mode" in names and len(names) == 15


def test_fill_valid_row(client, good_row):
    r = client.post("/fill", json={"row": good_row})
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["x-warnings"] == "0"
    v = read_values(r.content)
    assert v["full_name"] == "Bodhi Abernethy" and v["fee_due"] == "$510.00"


def test_fill_flatten(client, good_row):
    r = client.post("/fill", json={"row": good_row, "flatten": True})
    assert r.status_code == 200 and widget_count(r.content) == 0


def test_fill_invalid_row(client, good_row):
    r = client.post("/fill", json={"row": dict(good_row, **{"E-mail Address": "bad", "Course": "Nope"})})
    assert r.status_code == 422
    rules = {(i["field"], i["rule"]) for i in r.json()["issues"]}
    assert ("email", "regex") in rules and ("course", "choice") in rules


def test_fill_warning_header(client, good_row):
    r = client.post("/fill", json={"row": dict(good_row, **{"E-mail Address": "a" * 45 + "@example.org"})})
    assert r.status_code == 200 and r.headers["x-warnings"] == "1"


def test_fill_missing_body(client):
    assert client.post("/fill", json={}).status_code == 422


def test_automap_endpoint(client):
    r = client.post("/automap", json={"columns": ["DOB", "Mail", "Shoe Size"]})
    pairs = {(d["column"], d["field"]) for d in r.json()}
    assert ("DOB", "date_of_birth") in pairs and ("Mail", "email") in pairs
    assert all(d["column"] != "Shoe Size" for d in r.json())


def test_create_app_from_path(enrollment_pdf, tmp_path):
    p = tmp_path / "m.yaml"
    p.write_text(f"template: {enrollment_pdf}\nfields:\n  full_name: Name\n")
    c = TestClient(create_app(p))
    r = c.post("/fill", json={"row": {"Name": "Grace"}})
    assert r.status_code == 200 and read_values(r.content)["full_name"] == "Grace"
