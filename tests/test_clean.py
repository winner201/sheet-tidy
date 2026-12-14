"""Tests for the cleaning primitives."""

import datetime as dt

import pytest

from sheettidy.clean import (
    clean_cell,
    coerce_column,
    excel_serial_to_date,
    infer_column,
    normalize_header,
    parse_date,
    parse_number,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        (None, None),
        ("  hello  ", "hello"),
        ("\u3000全角空格\u3000", "全角空格"),
        ("a\u00a0b", "a b"),
        ("-", None),
        ("N/A", None),
        ("  ", None),
        ("１２３", "123"),  # full-width digits are normalised
        (12.5, 12.5),
    ],
)
def test_clean_cell(raw, expected):
    assert clean_cell(raw) == expected


def test_normalize_header_dedupes_and_fills():
    header = normalize_header([" 金额 ", None, "金额", "金额"])
    assert header == ["金额", "column_2", "金额_2", "金额_3"]


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("1,234.5", 1234.5),
        ("¥1,200", 1200.0),
        ("(500)", -500.0),
        ("12%", 0.12),
        (" 42 ", 42.0),
        (7, 7.0),
        (True, None),
        ("abc", None),
        (None, None),
    ],
)
def test_parse_number(raw, expected):
    assert parse_number(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("2026-01-31", dt.datetime(2026, 1, 31)),
        ("2026/1/31", dt.datetime(2026, 1, 31)),
        ("2026年1月31日", dt.datetime(2026, 1, 31)),
        ("20260131", dt.datetime(2026, 1, 31)),
        ("2026-01-31 08:30:00", dt.datetime(2026, 1, 31, 8, 30)),
        ("not a date", None),
        (None, None),
    ],
)
def test_parse_date(raw, expected):
    assert parse_date(raw) == expected


def test_parse_date_keeps_objects():
    value = dt.date(2026, 1, 31)
    assert parse_date(value) is value


def test_excel_serial():
    assert excel_serial_to_date(1) == dt.date(1900, 1, 1)
    assert excel_serial_to_date(46053) == dt.date(2026, 1, 31)


def test_infer_column():
    assert infer_column([1, 2, None]) == "int"
    assert infer_column([1.5, 2]) == "float"
    assert infer_column(["1,200", "¥3.5"]) == "number"
    assert infer_column(["1,200", "¥3"]) == "int"
    assert infer_column(["2026-01-01", "2026/02/03"]) == "date"
    assert infer_column([True, False]) == "bool"
    assert infer_column(["a", 1]) == "text"
    assert infer_column([None, None]) == "empty"


def test_coerce_column():
    assert coerce_column(["1,000", "2"], "int") == [1000, 2]
    assert coerce_column(["1.5", "2"], "float") == [1.5, 2.0]
    assert coerce_column(["2026-01-01"], "date") == [dt.datetime(2026, 1, 1)]
    assert coerce_column(["是", "no"], "bool") == [True, False]
