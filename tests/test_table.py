"""End-to-end tests for reading, tidying and writing tables."""

import json

import pytest

from sheettidy.table import read_rows, tidy_file, tidy_rows, write_table


def test_tidy_rows_end_to_end():
    raw = [
        ["2026年1月销售台账"],
        [],
        ["部门", "产品", "金额"],
        ["华东", "A", "1,200"],
        [None, "B", "300"],
        ["部门", "产品", "金额"],
        ["华南", "A", "450"],
        [None, None, "合计"],
        [None, None, "1,950"],
    ]
    result = tidy_rows(raw)
    assert result.header == ["部门", "产品", "金额"]
    assert result.rows == [
        ["华东", "A", 1200],
        ["华东", "B", 300],
        ["华南", "A", 450],
    ]
    assert result.report["header_row"] == 3
    assert result.report["repeated_headers_dropped"] == 1
    assert result.report["totals_rows_dropped"] == 2
    assert result.report["column_types"]["金额"] == "int"


def test_tidy_rows_manual_header():
    raw = [["标题"], ["a", "b"], [1, 2]]
    result = tidy_rows(raw, header_row=2)
    assert result.header == ["a", "b"]
    assert result.rows == [[1, 2]]
    assert result.report["header_detected"] is False


def test_tidy_rows_empty():
    with pytest.raises(ValueError):
        tidy_rows([])


def test_read_rows_csv(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8-sig")
    assert read_rows(path) == [["a", "b"], ["1", "2"]]


def test_read_rows_gbk_csv(tmp_path):
    path = tmp_path / "in.csv"
    path.write_bytes("部门,金额\n华东,100\n".encode("gbk"))
    assert read_rows(path) == [["部门", "金额"], ["华东", "100"]]


def test_read_rows_tsv(tmp_path):
    path = tmp_path / "in.tsv"
    path.write_text("a\tb\n1\t2\n", encoding="utf-8")
    assert read_rows(path) == [["a", "b"], ["1", "2"]]


def test_read_xlsx_and_multi_sheet(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "book.xlsx"
    workbook = openpyxl.Workbook()
    first = workbook.active
    first.title = "一月"
    first.append(["标题"])
    first.append(["姓名", "金额"])
    first.append(["张三", "1,000"])
    second = workbook.create_sheet("二月")
    second.append(["姓名", "金额"])
    second.append(["李四", 20])
    workbook.save(path)

    results = tidy_file(path, sheets="all")
    assert set(results) == {"一月", "二月"}
    assert results["一月"].rows == [["张三", 1000]]
    assert results["二月"].rows == [["李四", 20]]


def test_write_csv_json_jsonl(tmp_path):
    result = tidy_rows([["名称", "值"], ["甲", "1.5"], ["乙", "2.5"]])
    csv_path = write_table(result, tmp_path / "out.csv")
    text = csv_path.read_text(encoding="utf-8-sig")
    assert text.splitlines()[0] == "名称,值"
    assert text.splitlines()[1] == "甲,1.5"

    json_path = write_table(result, tmp_path / "out.json", fmt="json")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data == [{"名称": "甲", "值": 1.5}, {"名称": "乙", "值": 2.5}]

    jsonl_path = write_table(result, tmp_path / "out.jsonl")
    assert len(jsonl_path.read_text(encoding="utf-8").splitlines()) == 2
