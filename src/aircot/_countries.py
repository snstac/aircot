"""Country allocations are disjoint within, but not across, the two tables."""

import csv
import json
import logging
from bisect import bisect_right
from io import StringIO
from pathlib import Path
from typing import NamedTuple

from ._fields import Code, address, decode, text
from .constants import DEFAULT_COUNTRIES_FILE


class _Range(NamedTuple):
    start: int
    end: int
    country: str


def _load_ranges(path: Path) -> tuple[list[_Range], list[_Range]]:
    allocated: list[_Range] = []
    reserved: list[_Range] = []
    try:
        content = decode(path.read_bytes())
        try:
            rows = json.loads(content)
        except json.JSONDecodeError:
            rows = list(csv.DictReader(StringIO(content)))
    except (OSError, csv.Error) as exc:
        logging.getLogger(__name__).warning("Country lookup unavailable: %s", exc)
        return allocated, reserved

    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            start = address(row.get("start"))
            end = address(row.get("end"))
            name = text(row.get("country"))
            if start is None or end is None or start > end or not name:
                continue
            table = reserved if name.startswith("Reserved") else allocated
            table.append(_Range(start, end, name))
    return sorted(allocated), sorted(reserved)


_TABLES = _load_ranges(Path(DEFAULT_COUNTRIES_FILE))


def lookup_country(icao: Code) -> str | None:
    """Search specific allocations first, even if a reserved block starts there."""
    number = address(icao)
    if number is not None:
        for table in _TABLES:
            index = bisect_right(table, number, key=lambda entry: entry.start) - 1
            if index >= 0 and number <= table[index].end:
                return table[index].country
    return None
