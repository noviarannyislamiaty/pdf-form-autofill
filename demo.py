"""End-to-end demo for Saltmarsh Training Co. (fictional).

python demo.py   ->  regenerates templates + data, fills everything, writes outputs/
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from fastapi.testclient import TestClient  # noqa: E402

import generate_data  # noqa: E402
from pdfautofill.api import create_app  # noqa: E402
from pdfautofill.automap import suggest_mapping, suggestions_to_yaml  # noqa: E402
from pdfautofill.batch import run_batch  # noqa: E402
from pdfautofill.charts import validation_summary_chart  # noqa: E402
from pdfautofill.fields import discover_fields  # noqa: E402
from pdfautofill.filler import page_count, render_png, verify_filled, widget_count  # noqa: E402
from pdfautofill.io_utils import load_table  # noqa: E402
from pdfautofill.mapping import MappingConfig  # noqa: E402
from pdfautofill.overlay import load_layout, overlay_text  # noqa: E402
from pdfautofill.validation import process_row  # noqa: E402

OUT = ROOT / "outputs"


def main() -> dict:
    t0 = time.perf_counter()
    generate_data.main()
    for sub in ("enrollment", "certificates", "overlay"):
        shutil.rmtree(OUT / sub, ignore_errors=True)
    OUT.mkdir(exist_ok=True)
    df = load_table(ROOT / "data" / "students.csv")

    # 1. field discovery
    enr_cfg = MappingConfig.load(ROOT / "config" / "enrollment_mapping.yaml")
    cert_cfg = MappingConfig.load(ROOT / "config" / "certificate_mapping.yaml")
    enr_fields = discover_fields(enr_cfg.template)
    cert_fields = discover_fields(cert_cfg.template)
    (OUT / "enrollment_fields.json").write_text(json.dumps([f.to_dict() for f in enr_fields.values()], indent=2))
    types = {}
    for f in enr_fields.values():
        types[f.type] = types.get(f.type, 0) + 1
    print(f"[fields] enrollment form: {len(enr_fields)} fields {types}; certificate: {len(cert_fields)} fields")

    # 2. auto-mapper vs. the hand-written mapping (direct column fields only)
    sugg = suggest_mapping(list(df.columns), list(enr_fields))
    (OUT / "automap_draft.yaml").write_text(suggestions_to_yaml(sugg, "templates/enrollment_form.pdf"))
    truth = {n: s.column for n, s in enr_cfg.fields.items() if s.column}
    by_field = {s.field: s for s in sugg}
    correct = sum(1 for f, col in truth.items() if f in by_field and by_field[f].column == col)
    wrong = [(f, by_field[f].column) for f, col in truth.items() if f in by_field and by_field[f].column != col]
    missed = [f for f in truth if f not in by_field]
    with open(OUT / "automap_suggestions.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pdf_field", "suggested_column", "score", "confidence", "hand_mapping", "agrees"])
        for f in enr_fields:
            s = by_field.get(f)
            w.writerow([f, s.column if s else "", f"{s.score:.3f}" if s else "", s.confidence if s else "",
                        truth.get(f, "(computed)"), (s.column == truth[f]) if (s and f in truth) else ""])
    print(f"[automap] {len(sugg)} suggestions; agrees with hand mapping on {correct}/{len(truth)} direct fields;"
          f" wrong={wrong} missed={missed}")

    # 3. enrollment batch (editable output)
    enr = run_batch(enr_cfg, df, OUT / "enrollment")
    es = enr.summary()
    print(f"[enrollment] filled {es['filled']}/{es['rows_considered']}, rejected {es['rejected']},"
          f" errors {es['errors']}, warnings {es['warnings']}")

    # 4. read every filled PDF back with pypdf and compare to the intended values
    checked = mism = 0
    rows = df.to_dict(orient="records")
    for m in enr.manifest:
        if m["status"] != "filled":
            continue
        values, _ = process_row(enr_cfg, rows[m["row_number"] - 1], enr_fields, m["row_number"])
        probs = verify_filled(OUT / "enrollment" / m["output_file"], values, enr_fields)
        checked += len(values)
        mism += len(probs)
    print(f"[verify] read back {checked} field values from {es['filled']} PDFs: {mism} mismatches")

    # 5. certificates (filtered + flattened)
    cert = run_batch(cert_cfg, df, OUT / "certificates")
    cs = cert.summary()
    first_cert = next(m for m in cert.manifest if m["status"] == "filled")
    flat_widgets = widget_count(OUT / "certificates" / first_cert["output_file"])
    print(f"[certificates] filled {cs['filled']}, skipped by filter {cs['skipped_by_filter']},"
          f" widgets left after flatten: {flat_widgets}")

    # 6. overlay mode on the non-fillable letter
    layout = load_layout(ROOT / "config" / "attendance_overlay.yaml")
    (OUT / "overlay").mkdir(parents=True, exist_ok=True)
    overlay_problems = 0
    n_overlay = 10
    for i, row in enumerate(rows[:n_overlay], 1):
        res = overlay_text(layout["template"], layout["slots"], row)
        overlay_problems += len(res.problems)
        (OUT / "overlay" / f"attendance_{row['Student ID']}.pdf").write_bytes(res.pdf)
    print(f"[overlay] {n_overlay} letters written onto a PDF with {widget_count(layout['template'])} form fields;"
          f" fit problems: {overlay_problems}")

    # 7. API smoke test (in-process, no network)
    client = TestClient(create_app(enr_cfg))
    ok = client.post("/fill", json={"row": rows[1]})
    bad = client.post("/fill", json={"row": rows[3]})
    api = {"valid_row_status": ok.status_code, "valid_row_bytes": len(ok.content),
           "valid_row_content_type": ok.headers["content-type"],
           "invalid_row_status": bad.status_code,
           "invalid_row_rules": [i["rule"] for i in bad.json()["issues"]]}
    (OUT / "api_smoke.json").write_text(json.dumps(api, indent=2))
    print(f"[api] valid row -> {api['valid_row_status']} ({api['valid_row_bytes']} bytes PDF);"
          f" invalid row -> {api['invalid_row_status']} {api['invalid_row_rules']}")

    # 8. pictures
    sample = next(m for m in enr.manifest if m["status"] == "filled")
    render_png(OUT / "enrollment" / sample["output_file"], OUT / "filled_enrollment_page.png", dpi=110)
    render_png(OUT / "certificates" / first_cert["output_file"], OUT / "filled_certificate_page.png", dpi=100)
    render_png(next((OUT / "overlay").glob("*.pdf")), OUT / "overlay_letter_page.png", dpi=100)
    validation_summary_chart(es, [i.to_dict() for i in enr.issues], OUT / "validation_summary.png",
                             f"Enrollment batch: {es['rows_considered']} rows from students.csv")

    summary = {
        "enrollment_fields": len(enr_fields), "field_types": types,
        "automap": {"suggestions": len(sugg), "agree": correct, "direct_fields": len(truth),
                    "wrong": wrong, "missed": missed},
        "enrollment": es, "readback": {"values_checked": checked, "mismatches": mism},
        "certificates": cs, "certificate_widgets_after_flatten": flat_widgets,
        "merged_pages": {"enrollment": page_count(enr.merged_path), "certificates": page_count(cert.merged_path)},
        "overlay": {"letters": n_overlay, "fit_problems": overlay_problems},
        "api": api, "runtime_seconds": round(time.perf_counter() - t0, 2),
    }
    (OUT / "demo_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"[done] merged pages: {summary['merged_pages']}; runtime {summary['runtime_seconds']} s")
    return summary


if __name__ == "__main__":
    main()
