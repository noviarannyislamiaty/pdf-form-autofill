from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from generate_data import make_roster
from pdfautofill.fields import discover_fields
from pdfautofill.mapping import MappingConfig
from pdfautofill.templates import build_all

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def tpl_dir(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("templates")
    build_all(d)
    return d


@pytest.fixture(scope="session")
def enrollment_pdf(tpl_dir) -> Path:
    return tpl_dir / "enrollment_form.pdf"


@pytest.fixture(scope="session")
def certificate_pdf(tpl_dir) -> Path:
    return tpl_dir / "certificate.pdf"


@pytest.fixture(scope="session")
def letter_pdf(tpl_dir) -> Path:
    return tpl_dir / "attendance_letter_plain.pdf"


@pytest.fixture(scope="session")
def enr_fields(enrollment_pdf):
    return discover_fields(enrollment_pdf)


@pytest.fixture(scope="session")
def roster() -> pd.DataFrame:
    return make_roster().astype(str)


@pytest.fixture()
def enr_cfg(enrollment_pdf) -> MappingConfig:
    cfg = MappingConfig.load(ROOT / "config" / "enrollment_mapping.yaml")
    cfg.template = enrollment_pdf
    return cfg


@pytest.fixture()
def cert_cfg(certificate_pdf) -> MappingConfig:
    cfg = MappingConfig.load(ROOT / "config" / "certificate_mapping.yaml")
    cfg.template = certificate_pdf
    return cfg


@pytest.fixture()
def good_row(roster) -> dict:
    return roster.to_dict(orient="records")[1]
