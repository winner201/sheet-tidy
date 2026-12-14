"""Structural detection: where the header is, repeated headers, totals rows."""

from __future__ import annotations

import re

from .clean import clean_cell, normalize_header, parse_number

#: Rows that start with one of these words are treated as totals rows.
TOTALS_WORDS = re.compile(
    r"^(合计|总计|小计|总额|共计|累计|total|subtotal|sum)\b", re.IGNORECASE
)


def _non_empty(row: list[object]) -> list[object]:
    return [cell for cell in row if cell is not None]


def row_score(row: list[object], below: list[list[object]]) -> float:
    """Score how much *row* looks like a header row, given the rows under it.

    Title rows score low (one merged cell), data rows score low (mostly
    numbers), a real header scores high (filled, distinct, textual, and about
    as wide as the data below it).
    """
    cells = _non_empty(row)
    if not cells:
        return 0.0
    fill = len(cells) / len(row)
    distinct = len({str(c) for c in cells}) / len(cells)
    textual = sum(isinstance(c, str) for c in cells) / len(cells)
    numeric = sum(parse_number(c) is not None for c in cells) / len(cells)

    widths = [len(_non_empty(r)) for r in below[:5] if _non_empty(r)]
    width_match = 1.0
    if widths:
        average = sum(widths) / len(widths)
        width_match = 1.0 - min(1.0, abs(average - len(cells)) / max(1.0, len(cells)))

    return fill * distinct * textual * width_match * (1.0 - 0.7 * numeric)


def detect_header_row(rows: list[list[object]], max_scan: int = 20) -> int:
    """Return the 0-based index of the most likely header row.

    Scans at most the first *max_scan* rows and returns the earliest row on a
    near-tie, so a title row never wins over the real header.
    """
    if not rows:
        raise ValueError("cannot detect a header in an empty table")
    limit = min(max_scan, len(rows))
    best_index, best_score = 0, -1.0
    for index in range(limit):
        score = row_score(rows[index], rows[index + 1 :])
        if score > best_score + 1e-9:
            best_index, best_score = index, score
    return best_index


def _key(row: list[object]) -> tuple:
    return tuple("" if cell is None else str(cell).strip() for cell in row)


def strip_repeated_headers(
    rows: list[list[object]], header: list[object]
) -> tuple[list[list[object]], int]:
    """Drop rows that repeat the header (page breaks in printed exports)."""
    key = _key(header)
    kept, dropped = [], 0
    for row in rows:
        if _key(row) == key:
            dropped += 1
        else:
            kept.append(row)
    return kept, dropped


def is_totals_row(row: list[object], header: list[object] | None = None) -> bool:
    """True when *row* looks like a totals/footer line rather than data."""
    cells = _non_empty(row)
    if not cells:
        return False
    first = next((c for c in row if c is not None), None)
    if isinstance(first, str) and TOTALS_WORDS.match(first.strip()):
        return True
    # A lone label such as "合计" in any cell, with numbers around it.
    labels = [c for c in cells if isinstance(c, str) and TOTALS_WORDS.match(c.strip())]
    numbers = [c for c in cells if parse_number(c) is not None]
    if labels and numbers and len(cells) <= 3:
        return True
    if header is not None and len(cells) < max(2, len(_non_empty(header)) // 2):
        # A half-empty trailing row made only of numbers is a footer.
        if numbers and len(numbers) == len(cells):
            return True
    return False


def strip_totals(
    rows: list[list[object]], header: list[object] | None = None
) -> tuple[list[list[object]], int]:
    """Drop totals/footer rows."""
    kept = [row for row in rows if not is_totals_row(row, header)]
    return kept, len(rows) - len(kept)


def fill_group_header(header: list[object]) -> list[object]:
    """Forward-fill an empty header cell from the left (merged group headers)."""
    out: list[object] = []
    last: object = None
    for cell in header:
        if cell is None:
            out.append(last)
        else:
            out.append(cell)
            last = cell
    return out


def forward_fill_columns(rows: list[list[object]]) -> tuple[list[list[object]], list[int]]:
    """Forward-fill merged cells in the leading dimension columns.

    Exports often merge a 部门/类别 cell across its rows, and unmerging leaves
    the follow-up rows empty. Only the leading run of columns is touched: a
    column with blanks is filled down, and filling stops at the first
    fully-populated column, so free-text columns further right are left alone.
    Returns the new rows and the 0-based indexes filled.
    """
    if not rows:
        return rows, []
    width = max(len(r) for r in rows)
    padded = [list(r) + [None] * (width - len(r)) for r in rows]
    filled: list[int] = []
    for column in range(width):
        values = [r[column] for r in padded]
        if all(v is None for v in values):
            continue
        if all(v is not None for v in values):
            break
        last: object = None
        for row in padded:
            if row[column] is None:
                row[column] = last
            else:
                last = row[column]
        filled.append(column)
    return padded, filled
