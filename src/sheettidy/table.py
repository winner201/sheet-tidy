"""Reading messy tables, tidying them, and writing clean ones back out."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

from .clean import clean_cell, coerce_column, infer_column, normalize_header
from .detect import (
    detect_header_row,
    fill_group_header,
    forward_fill_columns,
    strip_repeated_headers,
    strip_totals,
)

CSV_SUFFIXES = {".csv", ".tsv", ".txt"}
XLSX_SUFFIXES = {".xlsx", ".xlsm"}
_DELIMITERS = {".tsv": "\t"}


@dataclass
class TidyResult:
    """A tidied table: clean header names plus typed rows."""

    header: list[str]
    rows: list[list[object]]
    report: dict = field(default_factory=dict)

    def to_dicts(self) -> list[dict[str, object]]:
        return [dict(zip(self.header, row)) for row in self.rows]


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def _sniff_delimiter(sample: str, suffix: str) -> str:
    if suffix in _DELIMITERS:
        return _DELIMITERS[suffix]
    first = next((line for line in sample.splitlines() if line.strip()), "")
    counts = {candidate: first.count(candidate) for candidate in (",", "\t", ";", "|")}
    best = max(counts, key=counts.get)
    return best if counts[best] else ","


def list_sheets(path: str | Path) -> list[str | None]:
    """Sheet names of a workbook, or ``[None]`` for plain CSV files."""
    path = Path(path)
    if path.suffix.lower() in XLSX_SUFFIXES:
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            return list(workbook.sheetnames)
        finally:
            workbook.close()
    return [None]


def read_rows(path: str | Path, sheet: str | None = None) -> list[list[object]]:
    """Read every raw row from a CSV/TSV/TXT or XLSX/XLSM file."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in CSV_SUFFIXES:
        text = _decode(path.read_bytes())
        delimiter = _sniff_delimiter(text, suffix)
        return [list(row) for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    if suffix in XLSX_SUFFIXES:
        from openpyxl import load_workbook

        workbook = load_workbook(path, data_only=True)
        try:
            worksheet = workbook[sheet] if sheet else workbook.active
            return [list(row) for row in worksheet.iter_rows(values_only=True)]
        finally:
            workbook.close()
    raise ValueError(f"unsupported file type: {path.suffix} (use .csv/.tsv/.txt/.xlsx/.xlsm)")


def tidy_rows(
    raw_rows: list[list[object]],
    *,
    header_row: int | None = None,
    forward_fill: bool = True,
    drop_repeated_headers: bool = True,
    drop_totals: bool = True,
    infer_types: bool = True,
) -> TidyResult:
    """Clean a raw grid: find the header, drop junk rows, type the columns.

    ``header_row`` is 1-based, like the row number you see in Excel. When it is
    ``None`` the header row is detected automatically.
    """
    input_rows = len(raw_rows)
    cleaned = [[clean_cell(cell) for cell in row] for row in raw_rows]
    raw = [(i, row) for i, row in enumerate(cleaned) if any(cell is not None for cell in row)]
    if not raw:
        raise ValueError("the table is empty")

    detected = header_row is None
    if detected:
        index = detect_header_row([row for _, row in raw])
    else:
        positions = [position for position, _ in raw]
        if header_row - 1 not in positions:
            raise ValueError(
                f"header row {header_row} is empty or out of range (1-{input_rows})"
            )
        index = positions.index(header_row - 1)
    original_index = raw[index][0]
    header_raw = raw[index][1]
    body = [row for _, row in raw[index + 1 :]]

    repeated = 0
    if drop_repeated_headers:
        body, repeated = strip_repeated_headers(body, header_raw)

    totals = 0
    if drop_totals:
        body, totals = strip_totals(body, header_raw)

    header = fill_group_header(header_raw) if forward_fill else header_raw
    filled_columns: list[int] = []
    if forward_fill:
        body, filled_columns = forward_fill_columns(body)

    width = max([len(header)] + [len(row) for row in body])
    header = list(header) + [None] * (width - len(header))
    body = [list(row) + [None] * (width - len(row)) for row in body]

    names = normalize_header(header)
    types: dict[str, str] = {}
    if infer_types and body:
        columns = list(zip(*body))
        coerced = []
        for name, column in zip(names, columns):
            kind = infer_column(list(column))
            types[name] = kind
            coerced.append(coerce_column(list(column), kind))
        rows = [list(row) for row in zip(*coerced)]
    else:
        rows = body
        if body:
            for name, column in zip(names, zip(*body)):
                types[name] = infer_column(list(column))

    report = {
        "header_row": original_index + 1,
        "header_detected": detected,
        "input_rows": input_rows,
        "output_rows": len(rows),
        "blank_rows_dropped": input_rows - len(raw),
        "repeated_headers_dropped": repeated,
        "totals_rows_dropped": totals,
        "forward_filled_columns": [names[i] for i in filled_columns if i < len(names)],
        "column_types": types,
    }
    return TidyResult(header=names, rows=rows, report=report)


def tidy_file(
    path: str | Path,
    *,
    sheets: str | list[str] | None = None,
    **options,
) -> dict[str, TidyResult]:
    """Tidy a file; with ``sheets="all"`` every sheet becomes an entry."""
    if sheets in ("all", ["all"]):
        names = [name for name in list_sheets(path) if name is not None]
    elif isinstance(sheets, str):
        names = [sheets]
    elif sheets:
        names = list(sheets)
    else:
        names = [None]

    results: dict[str, TidyResult] = {}
    for name in names:
        result = tidy_rows(read_rows(path, name), **options)
        if name is not None:
            result.report["sheet"] = name
        results[name or Path(path).stem] = result
    return results


def _json_default(value: object) -> str:
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def write_table(result: TidyResult, path: str | Path, fmt: str | None = None) -> Path:
    """Write a tidied table as CSV (Excel-friendly UTF-8 BOM), JSON or JSONL."""
    path = Path(path)
    fmt = (fmt or path.suffix.lstrip(".") or "csv").lower()
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt in ("csv", "tsv"):
        delimiter = "\t" if fmt == "tsv" else ","
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, delimiter=delimiter)
            writer.writerow(result.header)
            writer.writerows(result.rows)
    elif fmt == "json":
        path.write_text(
            json.dumps(result.to_dicts(), ensure_ascii=False, indent=2, default=_json_default),
            encoding="utf-8",
        )
    elif fmt == "jsonl":
        lines = [
            json.dumps(row, ensure_ascii=False, default=_json_default)
            for row in result.to_dicts()
        ]
        path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    else:
        raise ValueError(f"unsupported output format: {fmt}")
    return path
