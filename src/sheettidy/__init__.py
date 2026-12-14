"""sheet-tidy: turn messy Excel/CSV exports into clean, typed tables."""

from .clean import clean_cell, normalize_header, parse_date, parse_number
from .detect import detect_header_row, is_totals_row, strip_repeated_headers
from .table import TidyResult, read_rows, tidy_rows, write_table

__all__ = [
    "TidyResult",
    "clean_cell",
    "detect_header_row",
    "is_totals_row",
    "normalize_header",
    "parse_date",
    "parse_number",
    "read_rows",
    "strip_repeated_headers",
    "tidy_rows",
    "write_table",
]

__version__ = "0.1.0"
