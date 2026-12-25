"""Resolve one data row into PDF field values and validate them."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Mapping

from .expressions import ExpressionError, evaluate, render_template, _norm_name
from .fields import FieldInfo
from .mapping import FieldSpec, MappingConfig
from .transforms import TransformError, apply_transforms, to_bool, _s


@dataclass
class Issue:
    row_number: int
    row_key: str
    field: str
    rule: str
    severity: str  # "error" blocks the row, "warning" does not
    message: str
    value: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _lookup(row: Mapping[str, Any], column: str) -> Any:
    if column in row:
        return row[column]
    norm = _norm_name(column)
    for k, v in row.items():
        if _norm_name(str(k)) == norm:
            return v
    raise KeyError(column)


def resolve_value(spec: FieldSpec, row: Mapping[str, Any]) -> Any:
    if spec.value is not None:
        raw = spec.value
    elif spec.template is not None:
        raw = render_template(spec.template, row)
    elif spec.expr is not None:
        raw = evaluate(spec.expr, row)
    else:
        raw = _lookup(row, spec.column)
    if spec.default is not None and _s(raw).strip() == "":
        raw = spec.default
    return apply_transforms(raw, spec.transforms)


def _short(v: Any, n: int = 60) -> str:
    s = _s(v)
    return s if len(s) <= n else s[: n - 3] + "..."


def validate_value(spec: FieldSpec, value: Any, info: FieldInfo | None, row_number: int,
                   row_key: str) -> tuple[Any, list[Issue]]:
    """Return the normalised value and any issues for one field."""
    issues: list[Issue] = []

    def add(rule: str, msg: str, severity: str = "error") -> None:
        issues.append(Issue(row_number, row_key, spec.name, rule, severity, msg, _short(value)))

    ftype = info.type if info else "text"
    if ftype == "checkbox":
        try:
            value = to_bool(value)
        except TransformError as exc:
            add("type", str(exc))
            return None, issues
        if spec.required and not value:
            add("required", "box must be ticked")
        return value, issues

    text = "" if value is None else (_s(value) if not isinstance(value, str) else value)
    if text.strip() == "":
        if spec.required:
            add("required", "value is required")
        return "", issues

    if spec.regex and not re.fullmatch(spec.regex, text):
        add("regex", spec.regex_message or f"does not match pattern {spec.regex}")

    choices = spec.choices or (info.options if info and ftype in ("combo", "list", "radio") else None)
    if choices:
        if text not in choices:
            ci = {c.lower(): c for c in choices}
            if text.lower() in ci:
                text = ci[text.lower()]
            else:
                add("choice", f"{text!r} is not one of {choices}")

    if ftype == "text":
        limit = spec.max_len or (info.max_len if info else None)
        if limit and len(text) > limit:
            add("max_length", f"{len(text)} characters, field allows {limit}")
        elif info and info.visual_capacity and len(text) > info.visual_capacity:
            add("field_width", f"{len(text)} characters may not fit visibly (about {info.visual_capacity})",
                severity="warning")
    return text, issues


def process_row(config: MappingConfig, row: Mapping[str, Any], pdf_fields: dict[str, FieldInfo],
                row_number: int) -> tuple[dict[str, Any], list[Issue]]:
    key = ""
    if config.key_column:
        try:
            key = _s(_lookup(row, config.key_column))
        except KeyError:
            key = ""
    values: dict[str, Any] = {}
    issues: list[Issue] = []
    for name, spec in config.fields.items():
        try:
            raw = resolve_value(spec, row)
        except KeyError as exc:
            issues.append(Issue(row_number, key, name, "missing_column", "error",
                                f"column {exc.args[0]!r} not in data"))
            continue
        except (TransformError, ExpressionError) as exc:
            issues.append(Issue(row_number, key, name, "transform", "error", str(exc)))
            continue
        value, found = validate_value(spec, raw, pdf_fields.get(name), row_number, key)
        issues.extend(found)
        values[name] = value
    return values, issues


def has_errors(issues: list[Issue]) -> bool:
    return any(i.severity == "error" for i in issues)
