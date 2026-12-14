# sheet-tidy

Turn messy Excel/CSV exports into clean, typed tables.

Real exports rarely look like a database table: a title row on top, merged
header cells, the header repeated every printed page, a `合计` line at the
bottom, numbers stored as `¥1,234.00` text, dates as `2026年1月31日`. `sheet-tidy`
finds the real header, drops the junk rows, unmerges the group columns and
infers per-column types, so the result loads straight into a dataframe,
database or BI tool.

```bash
sheettidy 销售台账.xlsx -o clean.csv
```

## Install

```bash
pip install .            # CSV support only (stdlib)
pip install ".[xlsx]"     # + Excel support via openpyxl
```

Requires Python 3.9+.

## Usage

```text
sheettidy FILE [FILE ...] [-o OUT] [--format csv|tsv|json|jsonl]
          [--sheet NAME|all] [--header-row N] [--report report.json]
```

Examples:

```bash
# one sheet, auto-detected header, CSV out (UTF-8 BOM, opens fine in Excel)
sheettidy export.xlsx -o clean.csv

# every sheet in the workbook, one output file per sheet
sheettidy export.xlsx --sheet all -o clean.csv

# print JSON to stdout instead
sheettidy export.csv --format json -q

# a report of everything that was dropped or converted
sheettidy export.xlsx -o clean.csv --report report.json

# the header is at row 7 and the data is really under it
sheettidy export.xlsx --header-row 7
```

## What it does

1. **Reads** CSV/TSV/TXT (UTF-8, GBK/GB18030 and UTF-16 are detected
   automatically) or XLSX/XLSM (all sheets, via openpyxl).
2. **Cleans cells**: NFKC normalisation (full-width digits become ASCII),
   trims regular/non-breaking/ideographic spaces, maps `-`, `N/A`, `null` …
   to empty.
3. **Finds the header row** by scoring the first rows on fill, distinctness,
   text-vs-number ratio and width match with the data below. A title row never
   wins over the real header.
4. **Drops junk rows**: blank rows, repeated header rows (page breaks) and
   totals/footer lines (`合计`, `小计`, `total`, …).
5. **Unmerges**: fills empty group-header cells from the left, and fills
   merged dimension columns (the leading columns, like a merged `部门` cell)
   down.
6. **Normalises the header**: unique, non-empty names (`金额`, `金额_2`,
   `column_3` …).
7. **Infers column types**: `int`, `float`/`number`, `date`, `bool`, `text` and
   coerces cells accordingly (`1,234.5`, `¥1,200`, `(500)`, `12%`,
   `2026-01-31`, `2026/1/31`, `2026年1月31日`, …).
8. **Writes** CSV/TSV (UTF-8 BOM), JSON or JSONL.

Every step can be turned off (`--no-forward-fill`, `--keep-repeated-headers`,
`--keep-totals`, `--no-infer`) or pinned (`--header-row`).

## Library use

```python
from sheettidy import tidy_rows, read_rows, write_table

raw = read_rows("export.xlsx", sheet="一月")
result = tidy_rows(raw)
print(result.header)      # ['部门', '产品', '金额']
print(result.rows[:2])    # [['华东', 'A', 1200], ...]
print(result.report)      # what was detected / dropped / converted
write_table(result, "clean.csv")
```

## Limits

- `.xls` (the old binary format) is not supported; convert it to `.xlsx` first.
- Dates stored as bare Excel serial numbers are only recognised when the cell
  is date-formatted (openpyxl then returns a `datetime`); a plain number is
  always treated as a number.
- Merged-cell filling applies to the leading dimension columns; a merged
  column in the middle of a wide table is left as-is (pass `--no-forward-fill`
  if the heuristic ever guesses wrong).
- Text that parses as a number is converted (`00123` becomes `123`); use
  `--no-infer` when leading zeros matter.

## Development

```bash
pip install ".[dev]"
pytest
```

## License

MIT
