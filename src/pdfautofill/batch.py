"""Batch runner: rows -> validated values -> filled PDFs + manifest + error report."""
from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from .expressions import ExpressionError, evaluate, render_template
from .fields import discover_fields
from .filler import fill_pdf, merge_pdfs
from .mapping import ConfigError, MappingConfig
from .validation import Issue, has_errors, process_row

MANIFEST_COLUMNS = ["row_number", "row_key", "status", "output_file", "errors", "warnings", "bytes", "sha256"]


@dataclass
class BatchResult:
    manifest: list[dict] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    merged_path: Path | None = None
    skipped_by_filter: int = 0

    @property
    def filled(self) -> int:
        return sum(1 for m in self.manifest if m["status"] == "filled")

    @property
    def rejected(self) -> int:
        return sum(1 for m in self.manifest if m["status"] == "rejected")

    def summary(self) -> dict[str, Any]:
        by_rule: dict[str, int] = {}
        by_field: dict[str, int] = {}
        for i in self.issues:
            by_rule[f"{i.rule} ({i.severity})"] = by_rule.get(f"{i.rule} ({i.severity})", 0) + 1
            by_field[i.field] = by_field.get(i.field, 0) + 1
        return {
            "rows_considered": len(self.manifest),
            "skipped_by_filter": self.skipped_by_filter,
            "filled": self.filled,
            "rejected": self.rejected,
            "errors": sum(1 for i in self.issues if i.severity == "error"),
            "warnings": sum(1 for i in self.issues if i.severity == "warning"),
            "issues_by_rule": dict(sorted(by_rule.items())),
            "issues_by_field": dict(sorted(by_field.items())),
            "merged_pdf": str(self.merged_path.name) if self.merged_path else None,
        }


def output_filename(pattern: str, row: dict, row_number: int, used: set[str]) -> str:
    name = render_template(pattern, row, extra={"row_number": f"{row_number:04d}"})
    name = name.replace("/", "-").replace("\\", "-").strip() or f"{row_number:04d}.pdf"
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    stem, n, candidate = name[:-4], 2, name
    while candidate.lower() in used:
        candidate = f"{stem}_{n}.pdf"
        n += 1
    used.add(candidate.lower())
    return candidate


def run_batch(config: MappingConfig, data: pd.DataFrame, out_dir: str | Path, merge: bool = True,
              flatten: bool | None = None, write_files: bool = True) -> BatchResult:
    out_dir = Path(out_dir)
    pdf_fields = discover_fields(config.template)
    problems = config.check_against(pdf_fields)
    if problems:
        raise ConfigError("; ".join(problems))
    flatten = config.flatten if flatten is None else flatten
    template_bytes = Path(config.template).read_bytes()
    result = BatchResult()
    used: set[str] = set()
    filled_parts: list[bytes] = []
    if write_files:
        (out_dir / "pdfs").mkdir(parents=True, exist_ok=True)

    for idx, row in enumerate(data.to_dict(orient="records"), start=1):
        if config.where:
            try:
                if not evaluate(config.where, row):
                    result.skipped_by_filter += 1
                    continue
            except ExpressionError:
                result.skipped_by_filter += 1
                continue
        values, issues = process_row(config, row, pdf_fields, idx)
        result.issues.extend(issues)
        key = issues[0].row_key if issues else ""
        if not key and config.key_column:
            key = str(row.get(config.key_column, ""))
        n_err = sum(1 for i in issues if i.severity == "error")
        n_warn = len(issues) - n_err
        entry = {"row_number": idx, "row_key": key, "status": "rejected", "output_file": "",
                 "errors": n_err, "warnings": n_warn, "bytes": 0, "sha256": ""}
        if not has_errors(issues):
            pdf = fill_pdf(template_bytes, values, flatten=flatten)
            fname = output_filename(config.output_name, row, idx, used)
            if write_files:
                (out_dir / "pdfs" / fname).write_bytes(pdf)
            filled_parts.append(pdf)
            entry.update(status="filled", output_file=f"pdfs/{fname}", bytes=len(pdf),
                         sha256=hashlib.sha256(pdf).hexdigest()[:16])
        result.manifest.append(entry)

    if write_files:
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "manifest.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MANIFEST_COLUMNS)
            w.writeheader()
            w.writerows(result.manifest)
        with open(out_dir / "validation_report.csv", "w", newline="", encoding="utf-8") as fh:
            cols = ["row_number", "row_key", "field", "rule", "severity", "message", "value"]
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(i.to_dict() for i in result.issues)
        if merge and filled_parts:
            result.merged_path = out_dir / f"{config.name}_merged.pdf"
            result.merged_path.write_bytes(merge_pdfs(filled_parts))
        (out_dir / "summary.json").write_text(json.dumps(result.summary(), indent=2), encoding="utf-8")
    return result
