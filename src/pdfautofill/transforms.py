"""Value transforms applied between a CSV cell and a PDF field."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Callable

from .expressions import _coerce


class TransformError(ValueError):
    pass


DEFAULT_DATE_INPUTS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y", "%Y/%m/%d"]
TRUE_WORDS = {"y", "yes", "true", "t", "1", "x", "checked", "on", "ya"}
FALSE_WORDS = {"n", "no", "false", "f", "0", "", "off", "unchecked", "tidak"}


def _s(v: Any) -> str:
    v = _coerce(v) if not isinstance(v, bool) else v
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def parse_date(v: Any, formats: list[str] | None = None) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = _s(v).strip()
    if not s:
        raise TransformError("empty date")
    for fmt in formats or DEFAULT_DATE_INPUTS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise TransformError(f"unrecognised date {s!r}")


def t_date(v: Any, out: str = "%d/%m/%Y", inputs: list[str] | None = None) -> str:
    if _s(v).strip() == "":
        return ""
    return parse_date(v, inputs).strftime(out)


def t_phone(v: Any, format: str = "+## ### #### ####", default_country: str = "") -> str:
    """Format digits into a pattern where ``#`` is a digit slot.

    ``default_country`` is prepended when the number has a leading 0 trunk prefix."""
    s = _s(v).strip()
    if not s:
        return ""
    digits = re.sub(r"\D", "", s)
    if default_country and not s.startswith("+") and digits.startswith("0"):
        digits = default_country + digits[1:]
    slots = format.count("#")
    if len(digits) != slots:
        raise TransformError(f"phone {s!r} has {len(digits)} digits, expected {slots}")
    it = iter(digits)
    return "".join(next(it) if ch == "#" else ch for ch in format)


def t_currency(v: Any, symbol: str = "$", decimals: int = 2, thousands: str = ",") -> str:
    s = _s(v).strip()
    if not s:
        return ""
    try:
        amount = float(re.sub(r"[^\d.\-]", "", s))
    except ValueError as exc:
        raise TransformError(f"not an amount: {s!r}") from exc
    sign = "-" if amount < 0 else ""
    body = f"{abs(amount):,.{decimals}f}"
    if thousands != ",":
        body = body.replace(",", "\x00").replace(".", "." if thousands != "." else ",").replace("\x00", thousands)
    return f"{sign}{symbol}{body}"


def to_bool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    s = _s(v).strip().lower()
    if s in TRUE_WORDS:
        return True
    if s in FALSE_WORDS:
        return False
    raise TransformError(f"cannot read {v!r} as yes/no")


def t_map(v: Any, values: dict | None = None, default: Any = None) -> Any:
    values = {str(k).lower(): val for k, val in (values or {}).items()}
    key = _s(v).strip().lower()
    if key in values:
        return values[key]
    if default is not None:
        return default
    return v


def t_truncate(v: Any, length: int = 40, ellipsis: str = "") -> str:
    s = _s(v)
    return s if len(s) <= length else s[: max(0, length - len(ellipsis))] + ellipsis


def t_default(v: Any, value: Any = "") -> Any:
    return value if _s(v).strip() == "" else v


def t_number(v: Any, decimals: int = 0) -> str:
    s = _s(v).strip()
    if not s:
        return ""
    try:
        return f"{float(s):.{decimals}f}"
    except ValueError as exc:
        raise TransformError(f"not a number: {s!r}") from exc


def t_collapse_spaces(v: Any) -> str:
    return re.sub(r"\s+", " ", _s(v)).strip()


TRANSFORMS: dict[str, Callable[..., Any]] = {
    "strip": lambda v: _s(v).strip(),
    "upper": lambda v: _s(v).upper(),
    "lower": lambda v: _s(v).lower(),
    "title": lambda v: _s(v).title(),
    "collapse_spaces": t_collapse_spaces,
    "date": t_date,
    "phone": t_phone,
    "currency": t_currency,
    "bool": to_bool,
    "map": t_map,
    "truncate": t_truncate,
    "default": t_default,
    "number": t_number,
}


def apply_transforms(value: Any, specs: list | None) -> Any:
    """Apply a list of transform specs: ``["strip", {"date": {"out": "%d/%m/%Y"}}]``."""
    for spec in specs or []:
        if isinstance(spec, str):
            name, kwargs = spec, {}
        elif isinstance(spec, dict) and len(spec) == 1:
            name, kwargs = next(iter(spec.items()))
            kwargs = kwargs or {}
            if not isinstance(kwargs, dict):
                raise TransformError(f"arguments for {name!r} must be a mapping")
        else:
            raise TransformError(f"bad transform spec {spec!r}")
        fn = TRANSFORMS.get(name)
        if fn is None:
            raise TransformError(f"unknown transform {name!r}")
        try:
            value = fn(value, **kwargs)
        except TypeError as exc:
            raise TransformError(f"bad arguments for {name!r}: {exc}") from exc
    return value
