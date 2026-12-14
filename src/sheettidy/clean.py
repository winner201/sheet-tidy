"""Cell, header, number and date cleaning helpers.

Everything here is pure stdlib and works on the values a spreadsheet reader
hands back: strings, ints, floats, datetimes and ``None`` for empty cells.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata

#: Values that mean "nothing here" in real-world exports.
PLACEHOLDERS = frozenset(
    {"", "-", "--", "---", "—", "–", "/", "\\", "n/a", "na", "null", "none", "nan"}
)

_WHITESPACE = re.compile(r"\s+")
_CURRENCY = re.compile(r"^[¥￥$€£]\s*")


def clean_cell(value: object) -> object:
    """Normalise one raw cell value.

    * ``None`` stays ``None``
    * strings are NFKC-normalised (full-width digits/letters become ASCII),
      stripped of regular, non-breaking and ideographic spaces, and mapped to
      ``None`` when they are placeholders such as ``"-"`` or ``"N/A"``
    * dates, numbers and booleans are returned unchanged
    """
    if value is None:
        return None
    if isinstance(value, str):
        text = unicodedata.normalize("NFKC", value)
        text = text.replace("\u00a0", " ").replace("\u3000", " ")
        text = text.strip()
        if text.lower() in PLACEHOLDERS:
            return None
        return text
    return value


def normalize_header(names: list[object]) -> list[str]:
    """Turn raw header cells into unique, non-empty column names.

    Empty names become ``column_<n>``; duplicates get a ``_2``, ``_3`` … suffix
    and internal whitespace is collapsed.
    """
    out: list[str] = []
    seen: dict[str, int] = {}
    for index, name in enumerate(names):
        cleaned = clean_cell(name)
        base = f"column_{index + 1}" if cleaned is None else str(cleaned)
        base = _WHITESPACE.sub(" ", base).strip()
        count = seen.get(base, 0) + 1
        seen[base] = count
        out.append(base if count == 1 else f"{base}_{count}")
    return out


def parse_number(value: object) -> float | None:
    """Parse a spreadsheet number, or ``None`` when *value* is not numeric.

    Handles thousands separators (``1,234.5``), currency symbols (``¥1,234``),
    accounting negatives (``(1,234)``) and percentages (``12%`` -> ``0.12``).
    Booleans are not numbers.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()
    percent = text.endswith("%")
    if percent:
        text = text[:-1].strip()
    text = _CURRENCY.sub("", text)
    text = text.replace(",", "").replace(" ", "")
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if negative:
        number = -number
    return number / 100 if percent else number


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y.%m.%d",
    "%Y年%m月%d日",
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y/%m/%d %H:%M",
    "%Y%m%d",
    "%d/%m/%Y",
)


def parse_date(value: object) -> dt.date | dt.datetime | None:
    """Parse a date cell, or ``None`` when *value* is not a date.

    Accepts ``date``/``datetime`` objects (what openpyxl returns for
    date-formatted cells) and the usual string shapes:
    ``2026-01-31``, ``2026/1/31``, ``2026.01.31``, ``2026年1月31日``,
    ``20260131`` and date-times.
    """
    if isinstance(value, (dt.datetime, dt.date)):
        return value
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def excel_serial_to_date(value: float) -> dt.date:
    """Convert an Excel serial number to a date (1900 date system).

    Excel counts a non-existent 1900-02-29, so serials below 61 need a
    different epoch (the same fix openpyxl applies).
    """
    if value < 1:
        raise ValueError("Excel serial numbers start at 1 (1900-01-01)")
    if value < 61:
        return dt.date(1899, 12, 31) + dt.timedelta(days=float(value))
    return dt.date(1899, 12, 30) + dt.timedelta(days=float(value))


def infer_column(values: list[object]) -> str:
    """Guess the type of one column: ``empty``, ``bool``, ``int``, ``float``,
    ``number``, ``date`` or ``text``."""
    present = [v for v in values if v is not None]
    if not present:
        return "empty"
    if all(isinstance(v, bool) for v in present):
        return "bool"
    if all(isinstance(v, (dt.date, dt.datetime)) for v in present):
        return "date"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in present):
        return "int" if all(float(v).is_integer() for v in present) else "float"
    numbers = [parse_number(v) for v in present]
    if all(n is not None for n in numbers):
        return "int" if all(float(n).is_integer() for n in numbers) else "number"
    if all(parse_date(v) is not None for v in present):
        return "date"
    return "text"


def coerce_column(values: list[object], kind: str) -> list[object]:
    """Apply the column type guess to every cell in the column."""
    if kind in ("int", "float", "number"):
        out: list[object] = []
        for value in values:
            number = parse_number(value)
            if number is None:
                out.append(None)
            elif kind in ("int", "number") and float(number).is_integer():
                out.append(int(number))
            else:
                out.append(number)
        return out
    if kind == "date":
        return [parse_date(value) for value in values]
    if kind == "bool":
        out = []
        for value in values:
            if value is None:
                out.append(None)
            elif isinstance(value, bool):
                out.append(value)
            else:
                out.append(str(value).strip().lower() in ("true", "yes", "1", "是"))
        return out
    return values
