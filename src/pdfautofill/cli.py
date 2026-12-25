"""Command line interface: fields | automap | validate | fill | overlay."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .automap import suggest_mapping, suggestions_to_yaml
from .batch import run_batch
from .fields import discover_fields
from .io_utils import load_table
from .mapping import MappingConfig
from .overlay import load_layout, overlay_text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pdfautofill", description="Bulk PDF form auto-filler")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("fields", help="list form fields in a PDF")
    s.add_argument("pdf")
    s = sub.add_parser("automap", help="suggest a mapping from data columns to PDF fields")
    s.add_argument("pdf")
    s.add_argument("data")
    s.add_argument("--threshold", type=float, default=0.6)
    for name in ("validate", "fill"):
        s = sub.add_parser(name, help=f"{name} rows using a YAML mapping")
        s.add_argument("mapping")
        s.add_argument("data")
        s.add_argument("--out", default="out")
        if name == "fill":
            s.add_argument("--flatten", action="store_true")
            s.add_argument("--no-merge", action="store_true")
    s = sub.add_parser("overlay", help="write text onto a non-fillable PDF")
    s.add_argument("layout")
    s.add_argument("data")
    s.add_argument("--out", default="out_overlay")
    a = p.parse_args(argv)

    if a.cmd == "fields":
        print(json.dumps([f.to_dict() for f in discover_fields(a.pdf).values()], indent=2))
    elif a.cmd == "automap":
        cols = list(load_table(a.data).columns)
        sug = suggest_mapping(cols, list(discover_fields(a.pdf)), a.threshold)
        sys.stdout.write(suggestions_to_yaml(sug, a.pdf))
    elif a.cmd in ("validate", "fill"):
        cfg = MappingConfig.load(a.mapping)
        df = load_table(a.data)
        if a.cmd == "validate":
            res = run_batch(cfg, df, a.out, merge=False, write_files=False)
            for i in res.issues:
                print(f"row {i.row_number} [{i.row_key}] {i.field}: {i.rule} ({i.severity}) - {i.message}")
        else:
            res = run_batch(cfg, df, a.out, merge=not a.no_merge, flatten=True if a.flatten else None)
        print(json.dumps(res.summary(), indent=2))
    elif a.cmd == "overlay":
        layout = load_layout(a.layout)
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for n, row in enumerate(load_table(a.data).to_dict(orient="records"), 1):
            r = overlay_text(layout["template"], layout["slots"], row)
            (out / f"overlay_{n:04d}.pdf").write_bytes(r.pdf)
            for prob in r.problems:
                print(f"row {n}: {prob}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
