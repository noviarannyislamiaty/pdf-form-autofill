from datetime import date

import pytest

from pdfautofill.transforms import (TransformError, apply_transforms, parse_date, t_currency, t_date,
                                    t_phone, to_bool)


@pytest.mark.parametrize("raw", ["2001-03-25", "25/03/2001", "25-03-2001", "25.03.2001", "25 Mar 2001",
                                 "25 March 2001", "2001/03/25"])
def test_parse_date_formats(raw):
    assert parse_date(raw) == date(2001, 3, 25)


@pytest.mark.parametrize("raw", ["31/02/2001", "sometime in 1990", "", "2001-13-01"])
def test_parse_date_invalid(raw):
    with pytest.raises(TransformError):
        parse_date(raw)


def test_date_output_formats():
    assert t_date("2027-02-08") == "08/02/2027"
    assert t_date("2027-02-08", out="%d %B %Y") == "08 February 2027"
    assert t_date("2027-02-08", out="%m/%d/%Y") == "02/08/2027"
    assert t_date("") == ""


def test_date_custom_input_order_us():
    assert t_date("02/08/2027", out="%Y-%m-%d", inputs=["%m/%d/%Y"]) == "2027-02-08"


@pytest.mark.parametrize("raw", ["555-301-2244", "(555) 301 2244", "555.301.2244", "5553012244",
                                 " 555 301 2244 "])
def test_phone_normalises(raw):
    assert t_phone(raw, format="(###) ###-####") == "(555) 301-2244"


def test_phone_wrong_digit_count():
    with pytest.raises(TransformError):
        t_phone("555-12-345", format="(###) ###-####")


def test_phone_default_country_replaces_trunk_zero():
    assert t_phone("0812 3456 7890", format="+## ### #### ####", default_country="62") == "+62 812 3456 7890"


def test_phone_blank_passthrough():
    assert t_phone("") == ""


@pytest.mark.parametrize("raw,kwargs,expected", [
    ("510", {}, "$510.00"),
    ("1234567.891", {}, "$1,234,567.89"),
    (810.0, {"symbol": "EUR "}, "EUR 810.00"),
    ("-42", {}, "-$42.00"),
    ("1200", {"decimals": 0}, "$1,200"),
    ("1234.5", {"symbol": "Rp ", "thousands": "."}, "Rp 1.234,50"),
    ("$99.9", {}, "$99.90"),
    ("", {}, ""),
])
def test_currency(raw, kwargs, expected):
    assert t_currency(raw, **kwargs) == expected


def test_currency_bad():
    with pytest.raises(TransformError):
        t_currency("abc")


@pytest.mark.parametrize("raw", ["yes", "Y", "TRUE", "1", "x", "Checked", True, "ya"])
def test_bool_true(raw):
    assert to_bool(raw) is True


@pytest.mark.parametrize("raw", ["no", "N", "false", "0", "", False, "off", None])
def test_bool_false(raw):
    assert to_bool(raw) is False


def test_bool_unknown():
    with pytest.raises(TransformError):
        to_bool("maybe")


@pytest.mark.parametrize("specs,raw,expected", [
    (["strip", "upper"], "  ada ", "ADA"),
    (["lower"], "ONLINE", "online"),
    (["title"], "ada lovelace", "Ada Lovelace"),
    (["collapse_spaces"], "a   b \t c", "a b c"),
    ([{"map": {"values": {"on-site": "onsite"}}}], "On-Site", "onsite"),
    ([{"map": {"values": {"a": "b"}, "default": "z"}}], "q", "z"),
    ([{"truncate": {"length": 5, "ellipsis": "."}}], "abcdefgh", "abcd."),
    ([{"default": {"value": "N/A"}}], "", "N/A"),
    ([{"number": {"decimals": 1}}], "18", "18.0"),
    ([], "same", "same"),
    (["lower", {"map": {"values": {"on-site": "onsite"}}}], "ON-SITE", "onsite"),
])
def test_apply_transforms(specs, raw, expected):
    assert apply_transforms(raw, specs) == expected


@pytest.mark.parametrize("specs", [["nope"], [{"date": "bad"}], [{"a": 1, "b": 2}], [42],
                                   [{"currency": {"colour": "red"}}]])
def test_bad_transform_specs(specs):
    with pytest.raises(TransformError):
        apply_transforms("1", specs)


def test_number_transform_rejects_text():
    with pytest.raises(TransformError):
        apply_transforms("eighteen", [{"number": {}}])
