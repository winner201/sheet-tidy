"""Command line interface: ``sheettidy messy.xlsx -o clean.csv``."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

from .table import TidyResult, list_sheets, tidy_file, write_table


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sheettidy",
        description="Turn messy Excel/CSV exports into clean, typed tables.",
        epilog="Example: sheettidy export.xlsx -o clean.csv --sheet all --report report.json",
    )
    parser.add_argument("inputs", nargs="+", metavar="FILE", help="CSV/TSV/TXT or XLSX/XLSM files")
    parser.add_argument(
        "-o", "--output", help="output path (default: print CSV to stdout)"
    )
    parser.add_argument(
        "--format",
        choices=("csv", "tsv", "json", "jsonl"),
        help="output format (default: from the output suffix, else csv)",
    )
    parser.add_argument(
        "--sheet",
        default=None,
        help="sheet name, or 'all' for every sheet (xlsx only)",
    )
    parser.add_argument("--list-sheets", action="store_true", help="list sheet names and exit")
    parser.add_argument("--header-row", type=int, help="1-based header row (default: auto-detect)")
    parser.add_argument("--no-forward-fill", action="store_true", help="do not unmerge/fill group columns")
    parser.add_argument("--keep-repeated-headers", action="store_true", help="keep repeated header rows")
    parser.add_argument("--keep-totals", action="store_true", help="keep totals/footer rows")
    parser.add_argument("--no-infer", action="store_true", help="keep every column as text")
    parser.add_argument("--report", metavar="FILE", help="write a JSON report of what was changed")
    parser.add_argument("-q", "--quiet", action="store_true", help="no summary on stderr")
    return parser


def _render(result: TidyResult, fmt: str) -> str:
    """Render a table for stdout."""
    if fmt in ("csv", "tsv"):
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter="\t" if fmt == "tsv" else ",")
        writer.writerow(result.header)
        writer.writerows(result.rows)
        return buffer.getvalue()
    if fmt == "json":
        return json.dumps(result.to_dicts(), ensure_ascii=False, indent=2, default=str) + "\n"
    if fmt == "jsonl":
        return "".join(
            json.dumps(row, ensure_ascii=False, default=str) + "\n" for row in result.to_dicts()
        )
    raise ValueError(f"unsupported output format: {fmt}")


def _summary(name: str, report: dict) -> str:
    return (
        f"{name}: header row {report['header_row']}"
        f"{' (auto)' if report['header_detected'] else ''}, "
        f"{report['input_rows']} -> {report['output_rows']} rows, "
        f"dropped {report['repeated_headers_dropped']} repeated headers / "
        f"{report['totals_rows_dropped']} totals / "
        f"{report['blank_rows_dropped']} blank"
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_sheets:
        for path in args.inputs:
            for name in list_sheets(path):
                print(f"{path}: {name}" if name else path)
        return 0

    options = dict(
        header_row=args.header_row,
        forward_fill=not args.no_forward_fill,
        drop_repeated_headers=not args.keep_repeated_headers,
        drop_totals=not args.keep_totals,
        infer_types=not args.no_infer,
    )

    reports: dict[str, dict] = {}
    for path in args.inputs:
        results = tidy_file(path, sheets=args.sheet, **options)
        reports[path] = {}
        for name, result in results.items():
            reports[path][name] = result.report
            if not args.quiet:
                print(_summary(f"{path}[{name}]", result.report), file=sys.stderr)
            if not args.output:
                sys.stdout.write(_render(result, args.format or "csv"))
                continue
            output = Path(args.output)
            if len(results) > 1:
                output = output.with_name(f"{output.stem}.{name}{output.suffix or '.csv'}")
            write_table(result, output, fmt=args.format)
            if not args.quiet:
                print(f"  -> {output}", file=sys.stderr)

    if args.report:
        Path(args.report).write_text(
            json.dumps(reports, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )
        if not args.quiet:
            print(f"report -> {args.report}", file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
