"""Load tabular input (CSV always; Excel when openpyxl is available)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_table(path: str | Path, sheet: str | int = 0) -> pd.DataFrame:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".csv", ".txt"):
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    elif suffix in (".xlsx", ".xlsm"):
        df = pd.read_excel(path, sheet_name=sheet, dtype=str).fillna("")  # needs openpyxl
    else:
        raise ValueError(f"unsupported input type: {suffix}")
    df.columns = [str(c).strip() for c in df.columns]
    return df
