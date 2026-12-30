"""Read the bundled TAK-ADSB-ID formats and user-provided aircraft lists."""

import csv
import json
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import TypedDict

from ._fields import Code, Text, decode, hex_key, registration

Row = dict[str, object]


class KnownDatabase(TypedDict):
    rows: list[Row]
    hex_index: dict[str, Row]
    reg_index: dict[str, Row]


_ALIASES = {
    "HEXID": "HEX",
    "ICAO": "HEX",
    "REGISTRATION": "REG",
    "TAIL": "REG",
    "TYPE_COT": "COT",
    "COTTYPE": "COT",
    "COT TYPE": "COT",
}


def _column(name: str) -> str:
    key = name.strip().strip('"').strip().upper()
    return _ALIASES.get(key, key)


def _csv_rows(lines: Iterable[str]) -> Iterator[Row]:
    header: list[str] = []
    for cells in csv.reader(lines, skipinitialspace=True):
        if not cells or not any(cell.strip() for cell in cells):
            continue
        if cells[0].lstrip().startswith("#"):
            # TAK-ADSB-ID puts a quoted column header in a comment.
            if not header:
                cells[0] = cells[0].lstrip()[1:]
                names = [_column(cell) for cell in cells]
                if "HEX" in names or "REG" in names:
                    header = names
            continue
        if not header:
            header = [_column(cell) for cell in cells]
            continue
        # Ignore surplus cells; a truncated row can still have a useful key.
        yield {
            key: cells[i].strip() if i < len(cells) else ""
            for i, key in enumerate(header)
            if key and not key.startswith("#")
        }


def _json_rows(data: object) -> Iterator[Row]:
    if isinstance(data, dict) and "aircraft" in data:
        data = data["aircraft"]
    if isinstance(data, list):
        for row in data:
            if isinstance(row, dict):
                yield {_column(key): value for key, value in row.items()}
    elif isinstance(data, dict):
        # Compact cotdb_indexed.json: address -> [cot, reg, type, operator, icon].
        columns = ("COT", "REG", "TYPE", "OPERATOR", "ICONTYPE")
        for key, values in data.items():
            if hex_key(key) and isinstance(values, list) and values:
                yield {"HEX": key, **dict(zip(columns, values, strict=False))}


def _rows(path: Path) -> Iterator[Row]:
    if path.suffix.lower() == ".json":
        yield from _json_rows(json.loads(path.read_text(encoding="utf-8-sig")))
    else:
        # Decode per line: a Latin-1 row must not corrupt UTF-8 rows around it.
        with path.open("rb") as source:
            yield from _csv_rows(decode(line) for line in source)


def read_known_craft(known_file: str | Path) -> KnownDatabase:
    """Index usable CSV or JSON records. The last row wins for each duplicate key."""
    db: KnownDatabase = {"rows": [], "hex_index": {}, "reg_index": {}}
    for row in _rows(Path(known_file)):
        hex_id = hex_key(row.get("HEX"))
        reg = registration(row.get("REG"))
        if hex_id or reg:
            db["rows"].append(row)
        if hex_id:
            db["hex_index"][hex_id] = row
        if reg:
            db["reg_index"][reg] = row
    return db


def get_known_craft(
    filter_db: Mapping[str, object] | None,
    icao_hex: Code = None,
    reg: Text = None,
) -> Row:
    """Prefer an exact address match, then registration, otherwise an empty dict."""
    if not isinstance(filter_db, Mapping):
        return {}
    for name, key in (
        ("hex_index", hex_key(icao_hex)),
        ("reg_index", registration(reg)),
    ):
        index = filter_db.get(name)
        if key and isinstance(index, Mapping):
            row = index.get(key)
            if isinstance(row, dict) and row:
                return row
    return {}
