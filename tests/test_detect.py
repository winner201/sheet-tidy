"""Tests for header detection and structural cleanup."""

from sheettidy.detect import (
    detect_header_row,
    fill_group_header,
    forward_fill_columns,
    is_totals_row,
    strip_repeated_headers,
    strip_totals,
)

MESSY = [
    ["某某公司 2026 年 1 月销售台账"],
    [],
    ["部门", "产品", None, "金额"],
    ["华东", "A", "台", "1,200"],
    ["华东", "B", "台", "300"],
    ["部门", "产品", None, "金额"],
    ["华南", "A", "台", "450"],
    [None, None, None, "合计"],
    [None, None, None, "1,950"],
]


def test_detect_header_skips_title_and_blank_rows():
    rows = [[c for c in row] for row in MESSY if row]
    assert detect_header_row(rows) == 1  # 0-based, after the title row


def test_detect_header_prefers_text_over_numbers():
    rows = [["2026", "1", "2"], ["名称", "数量", "单价"], ["苹果", "3", "5"]]
    assert detect_header_row(rows) == 1


def test_strip_repeated_headers():
    header = ["部门", "产品", None, "金额"]
    kept, dropped = strip_repeated_headers(MESSY[3:], header)
    assert dropped == 1
    assert ["华南", "A", "台", "450"] in kept


def test_totals_row_and_strip():
    header = ["部门", "产品", None, "金额"]
    assert is_totals_row([None, None, None, "合计"], header)
    assert is_totals_row(["合计", 100, 200])
    assert not is_totals_row(["华东", "A", "台", "1200"], header)
    kept, dropped = strip_totals(MESSY[3:], header)
    assert dropped == 2


def test_fill_group_header():
    assert fill_group_header(["2025年", None, None, "合计"]) == [
        "2025年",
        "2025年",
        "2025年",
        "合计",
    ]


def test_forward_fill_merged_group_column():
    rows = [
        ["华东", "A", 1],
        [None, "B", 2],
        [None, "C", 3],
        ["华南", "A", 4],
    ]
    filled, columns = forward_fill_columns(rows)
    assert columns == [0]
    assert [row[0] for row in filled] == ["华东", "华东", "华东", "华南"]


def test_forward_fill_leaves_free_text_alone():
    rows = [["甲", "note one"], ["乙", None], ["丙", "note two"]]
    filled, columns = forward_fill_columns(rows)
    assert columns == []
    assert filled[1][1] is None
