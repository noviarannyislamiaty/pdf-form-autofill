"""Generate the demo templates and a synthetic student roster (fixed seed).

Run:  python scripts/generate_data.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pdfautofill.templates import COURSES, build_all  # noqa: E402

SEED = 20261225
FIRST = ["Amara", "Bodhi", "Callum", "Dara", "Elif", "Farid", "Greta", "Hana", "Ilya", "Joss", "Kemi",
         "Lior", "Mina", "Noor", "Oren", "Priya", "Quinn", "Rafa", "Sami", "Tova", "Uma", "Vik", "Wren", "Yara"]
LAST = ["Abernethy", "Brookfield", "Castellan", "Dunmore", "Ellery", "Fairweather", "Galloway", "Hartwell",
        "Ivers", "Jarrow", "Kestrel", "Lindqvist", "Marlow", "Northcott", "Okafor", "Pennick", "Rowntree",
        "Saltonstall", "Thackeray", "Underhill", "Vance", "Whitcombe"]
STREETS = ["Harbour Lane", "Quay Street", "Reedbed Road", "Tidewater Close", "Dune Walk", "Heron Way"]
TOWNS = ["Saltmarsh Bay", "Eastreach", "Kelp Point", "Gullhaven"]
MODES = ["Online", "onsite", "Hybrid", "ONLINE", "On-site"]
NOTES = ["", "", "Prefers morning sessions.", "Will bring own laptop.",
         "Employer is paying the fee; invoice the HR team.", "", "Returning student."]


def make_roster(n: int = 60, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        dob = pd.Timestamp("1975-01-01") + pd.Timedelta(days=int(rng.integers(0, 365 * 33)))
        start = pd.Timestamp("2027-01-11") + pd.Timedelta(weeks=int(rng.integers(0, 10)))
        dob_fmt = ["%Y-%m-%d", "%d/%m/%Y", "%d %b %Y"][i % 3]
        area, mid, end = rng.integers(200, 999), rng.integers(100, 999), rng.integers(1000, 9999)
        phone_fmt = ["555-{m}-{e}", "(555) {m} {e}", "555.{m}.{e}", "555{m}{e}"][i % 4]
        status = "completed" if rng.random() < 0.7 else "enrolled"
        rows.append({
            "Student ID": f"S{1001 + i}",
            "First Name": first,
            "Last Name": last,
            "E-mail Address": f"{first.lower()}.{last.lower()}{i}@example.org",
            "Mobile No": phone_fmt.format(m=mid, e=end),
            "DOB": dob.strftime(dob_fmt),
            "Course": COURSES[int(rng.integers(0, len(COURSES)))],
            "Mode": MODES[int(rng.integers(0, len(MODES)))],
            "Start": start.strftime("%Y-%m-%d"),
            "Fee (USD)": f"{int(rng.choice([450, 600, 750, 900, 1200]))}",
            "Discount %": f"{int(rng.choice([0, 0, 0, 10, 15, 25]))}",
            "Terms Accepted": rng.choice(["yes", "Y", "TRUE"]),
            "Marketing Opt-in": rng.choice(["yes", "no", "no", ""]),
            "Access Needs": rng.choice(["no", "no", "no", "yes"]),
            "Street Address": f"{int(rng.integers(1, 120))} {rng.choice(STREETS)}",
            "City": rng.choice(TOWNS),
            "Postcode": f"SB{int(rng.integers(1, 9))} {int(rng.integers(1, 9))}{rng.choice(list('ABDEFGHJ'))}{rng.choice(list('LNPQRSTUW'))}",
            "Notes": rng.choice(NOTES),
            "Status": status,
            "Completion Date": (start + pd.Timedelta(weeks=6)).strftime("%Y-%m-%d") if status == "completed" else "",
            "Final Grade": rng.choice(["Pass", "Merit", "Distinction"]) if status == "completed" else "",
            "Hours": f"{int(rng.choice([12, 18, 24, 30]))}",
            "Attendance %": f"{int(rng.integers(72, 101))}",
        })
        _ = area
    df = pd.DataFrame(rows)

    # Deliberate data-quality problems (documented in README) -----------------
    def put(idx: int, col: str, val: str) -> None:
        df.loc[idx, col] = val

    put(3, "E-mail Address", "amara.at.example.org")               # bad email
    put(11, "E-mail Address", "noor@@example")                     # bad email
    put(19, "E-mail Address", "")                                  # missing email
    put(5, "First Name", ""); put(5, "Last Name", "")              # missing name
    put(27, "Course", "Advanced Basket Weaving")                   # not a dropdown option
    put(33, "Course", "sql for analysts")                          # case fixed automatically
    put(8, "Mode", "carrier pigeon")                               # not a radio option
    put(14, "Mobile No", "555-12-345")                             # too few digits
    put(22, "DOB", "31/02/2001")                                   # impossible date
    put(40, "DOB", "sometime in 1990")                             # unparseable
    put(17, "Terms Accepted", "no")                                # required box not ticked
    put(30, "Terms Accepted", "maybe")                             # not a yes/no value
    put(36, "First Name", "Maximiliana-Josephine Alexandrina")     # too long for the field
    put(36, "Last Name", "Fairweather-Saltonstall")
    put(44, "E-mail Address", "priya.saltonstall-whitcombe.enrolments44@example.org")  # long: width warning
    put(51, "E-mail Address", "wren.underhill-thackeray.training.desk51@example.org")  # long: width warning
    put(47, "DOB", "2012-06-01")                                   # under 18 -> is_adult unticked (valid)
    return df


def main() -> None:
    build_all(ROOT / "templates")
    df = make_roster()
    (ROOT / "data").mkdir(exist_ok=True)
    df.to_csv(ROOT / "data" / "students.csv", index=False)
    print(f"wrote templates/ and data/students.csv ({len(df)} rows, seed {SEED})")


if __name__ == "__main__":
    main()
