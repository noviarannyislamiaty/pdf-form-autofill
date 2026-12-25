"""A tiny, safe expression evaluator for computed fields and conditions.

Only arithmetic, comparisons, boolean logic, conditional expressions, constants,
column names and a whitelist of functions are allowed. No attribute access, no
subscripts, no imports - so a mapping file cannot run arbitrary code.
"""
from __future__ import annotations

import ast
import math
import operator
import re
from typing import Any, Mapping

_NUMERIC = re.compile(r"^\s*-?\d+(\.\d+)?\s*$")


class ExpressionError(ValueError):
    pass


def _coerce(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, str):
        s = v.strip()
        if s == "":
            return None
        if _NUMERIC.match(s):
            return float(s) if "." in s else int(s)
        return s
    return v


def _num(v: Any) -> float:
    v = _coerce(v)
    if v is None:
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError) as exc:
        raise ExpressionError(f"not a number: {v!r}") from exc


def _years_between(a: Any, b: Any) -> int:
    """Whole years from date ``a`` to date ``b`` (e.g. age at course start)."""
    from .transforms import TransformError, parse_date

    try:
        d1, d2 = parse_date(a), parse_date(b)
    except TransformError as exc:
        raise ExpressionError(str(exc)) from exc
    return d2.year - d1.year - ((d2.month, d2.day) < (d1.month, d1.day))


FUNCTIONS = {
    "years_between": _years_between,
    "round": round,
    "min": min,
    "max": max,
    "abs": abs,
    "len": lambda v: len(str(v)) if v is not None else 0,
    "str": lambda v: "" if v is None else str(v),
    "upper": lambda v: "" if v is None else str(v).upper(),
    "lower": lambda v: "" if v is None else str(v).lower(),
    "num": _num,
    "blank": lambda v: v is None or str(v).strip() == "",
    "concat": lambda *a: "".join("" if x is None else str(x) for x in a),
    "if_": lambda c, a, b: a if c else b,
}

_BIN = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
}
_CMP = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
    ast.Gt: operator.gt, ast.GtE: operator.ge, ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}


def _norm_name(name: str) -> str:
    return re.sub(r"[^0-9a-z]+", "_", name.strip().lower()).strip("_")


def evaluate(expr: str, row: Mapping[str, Any], extra: Mapping[str, Any] | None = None) -> Any:
    """Evaluate ``expr`` against ``row``. Column names are matched after normalising
    to snake_case, so ``fee_usd`` refers to a column called ``Fee (USD)``."""
    env: dict[str, Any] = {}
    for k, v in row.items():
        env[_norm_name(str(k))] = _coerce(v)
    if extra:
        env.update({k: _coerce(v) for k, v in extra.items()})
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError(f"syntax error in {expr!r}") from exc
    return _eval(tree.body, env)


def _eval(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in ("True", "False", "None"):
            return {"True": True, "False": False, "None": None}[node.id]
        if node.id not in env:
            raise ExpressionError(f"unknown column {node.id!r}")
        return env[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        a, b = _eval(node.left, env), _eval(node.right, env)
        if isinstance(node.op, ast.Add) and (isinstance(a, str) or isinstance(b, str)):
            return f"{'' if a is None else a}{'' if b is None else b}"
        try:
            return _BIN[type(node.op)](_num(a), _num(b))
        except ZeroDivisionError as exc:
            raise ExpressionError("division by zero") from exc
    if isinstance(node, ast.UnaryOp):
        v = _eval(node.operand, env)
        if isinstance(node.op, ast.USub):
            return -_num(v)
        if isinstance(node.op, ast.Not):
            return not v
    if isinstance(node, ast.BoolOp):
        vals = [_eval(v, env) for v in node.values]
        return all(vals) if isinstance(node.op, ast.And) else any(vals)
    if isinstance(node, ast.Compare):
        left = _eval(node.left, env)
        for op, comp in zip(node.ops, node.comparators):
            right = _eval(comp, env)
            if type(op) not in _CMP:
                raise ExpressionError("unsupported comparison")
            try:
                ok = _CMP[type(op)](left, right)
            except TypeError:
                ok = False
            if not ok:
                return False
            left = right
        return True
    if isinstance(node, ast.IfExp):
        return _eval(node.body, env) if _eval(node.test, env) else _eval(node.orelse, env)
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval(e, env) for e in node.elts]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        fn = FUNCTIONS.get(node.func.id)
        if fn is None:
            raise ExpressionError(f"function not allowed: {node.func.id}")
        return fn(*[_eval(a, env) for a in node.args])
    raise ExpressionError(f"expression element not allowed: {type(node).__name__}")


_TPL = re.compile(r"\{([^{}|]+?)((?:\|[a-z_]+)*)\}")


def _slug(s: str) -> str:
    return re.sub(r"[^0-9a-z]+", "-", s.lower()).strip("-") or "blank"


TEMPLATE_FILTERS = {
    "upper": lambda s: s.upper(),
    "lower": lambda s: s.lower(),
    "title": lambda s: s.title(),
    "strip": lambda s: s.strip(),
    "slug": _slug,
    "initial": lambda s: s[:1].upper(),
}


def render_template(tpl: str, row: Mapping[str, Any], extra: Mapping[str, Any] | None = None) -> str:
    """Render ``"{first_name} {last_name|upper}"`` against a row."""
    env = {_norm_name(str(k)): v for k, v in row.items()}
    if extra:
        env.update(extra)

    def repl(m: re.Match) -> str:
        key = _norm_name(m.group(1))
        if key not in env:
            raise ExpressionError(f"unknown column {m.group(1)!r} in template")
        v = env[key]
        if v is None or (isinstance(v, float) and math.isnan(v)):
            s = ""
        elif isinstance(v, float) and v.is_integer():
            s = str(int(v))
        else:
            s = str(v)  # strings are kept verbatim, so "01234" keeps its zero
        for flt in filter(None, m.group(2).split("|")):
            if flt not in TEMPLATE_FILTERS:
                raise ExpressionError(f"unknown template filter {flt!r}")
            s = TEMPLATE_FILTERS[flt](s)
        return s

    return re.sub(r"\s{2,}", " ", _TPL.sub(repl, tpl)).strip()
