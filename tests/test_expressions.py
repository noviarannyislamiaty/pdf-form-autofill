import pytest

from pdfautofill.expressions import ExpressionError, evaluate, render_template

ROW = {"Fee (USD)": "900", "Discount %": "10", "Status": "completed", "First Name": "Ada",
       "Last Name": "lovelace", "DOB": "1990-05-01", "Start": "2027-02-01", "Blank": "", "Hours": "18.5"}


@pytest.mark.parametrize("expr,expected", [
    ("fee_usd * (1 - discount / 100)", 810.0),
    ("round(num(fee_usd) / 7, 2)", 128.57),
    ("fee_usd + 100", 1000),
    ("fee_usd - discount", 890),
    ("fee_usd // 100", 9),
    ("fee_usd % 7", 4),
    ("-discount", -10),
    ("hours * 2", 37.0),
    ("max(fee_usd, 1000)", 1000),
    ("min(fee_usd, 1000)", 900),
    ("abs(-3)", 3),
])
def test_arithmetic(expr, expected):
    assert evaluate(expr, ROW) == pytest.approx(expected)


@pytest.mark.parametrize("expr,expected", [
    ("status == 'completed'", True),
    ("status != 'completed'", False),
    ("fee_usd > 500 and discount >= 10", True),
    ("fee_usd < 500 or discount == 10", True),
    ("not blank(status)", True),
    ("blank(blank)", True),
    ("status in ['completed', 'passed']", True),
    ("status not in ['enrolled']", True),
    ("100 < fee_usd < 1000", True),
    ("'yes' if fee_usd > 800 else 'no'", "yes"),
    ("if_(discount > 50, 'big', 'small')", "small"),
    ("years_between(dob, start) >= 18", True),
    ("years_between(dob, start)", 36),
    ("concat(upper(first_name), '-', len(last_name))", "ADA-8"),
    ("first_name + ' ' + last_name", "Ada lovelace"),
])
def test_logic_and_functions(expr, expected):
    assert evaluate(expr, ROW) == expected


def test_years_between_birthday_not_reached():
    assert evaluate("years_between(a, b)", {"a": "2009-06-02", "b": "2027-06-01"}) == 17


@pytest.mark.parametrize("expr", [
    "__import__('os')", "fee_usd.__class__", "open('x')", "[x for x in 'ab']", "ROW['a']",
    "lambda: 1", "eval('1')",
])
def test_unsafe_expressions_rejected(expr):
    with pytest.raises(ExpressionError):
        evaluate(expr, ROW)


@pytest.mark.parametrize("expr", ["missing_col + 1", "1 +", "fee_usd / 0", "num(status)",
                                  "years_between(status, start)"])
def test_bad_expressions(expr):
    with pytest.raises(ExpressionError):
        evaluate(expr, ROW)


@pytest.mark.parametrize("tpl,expected", [
    ("{first_name} {last_name}", "Ada lovelace"),
    ("{first_name|upper} {last_name|title}", "ADA Lovelace"),
    ("{last_name|slug}", "lovelace"),
    ("{first_name|initial}. {last_name|title}", "A. Lovelace"),
    ("{blank} {first_name}", "Ada"),
    ("ID-{Fee (USD)}", "ID-900"),
])
def test_render_template(tpl, expected):
    assert render_template(tpl, ROW) == expected


def test_template_preserves_newlines():
    assert render_template("{first_name}\n{last_name}", ROW) == "Ada\nlovelace"


def test_template_unknown_column_and_filter():
    with pytest.raises(ExpressionError):
        render_template("{nope}", ROW)
    with pytest.raises(ExpressionError):
        render_template("{first_name|shout}", ROW)


def test_template_keeps_leading_zeros():
    assert render_template("{postcode}-{n}", {"Postcode": "01234", "n": 7.0}) == "01234-7"
