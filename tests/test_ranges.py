"""Inclusive address bounds and country allocation regressions."""

import json
from pathlib import Path

import pytest

import aircot
from aircot import _countries
from aircot._fields import Code


@pytest.mark.parametrize(
    ("start", "end", "kind", "before", "after"),
    [
        (0xA00000, 0xADF7C7, "CIV", "", "MIL"),
        (0xADF7C8, 0xAFFFFF, "MIL", "CIV", ""),
        (0xC00000, 0xC0CDF8, "CIV", "", "MIL"),
        (0xC0CDF9, 0xC3FFFF, "MIL", "CIV", ""),
        (0xC80000, 0xC87DFF, "CIV", "", ""),
        (0xC87E00, 0xC87EFF, "", "CIV", "MIL"),  # NZ ground transponders
        (0xC87F00, 0xC87FFF, "MIL", "", ""),
        (0x7C0000, 0x7FFFFF, "CIV", "", ""),
        (0x7CF800, 0x7CFAFF, "MIL", "CIV", "CIV"),
        (0x400000, 0x43FFFF, "CIV", "", ""),
        (0x43C000, 0x43CFFF, "MIL", "CIV", "CIV"),
    ],
)
def test_range_edges(start: int, end: int, kind: str, before: str, after: str) -> None:
    for addr, expected in (
        (start - 1, before),
        (start, kind),
        (end, kind),
        (end + 1, after),
    ):
        nested = 0x7CF800 <= addr <= 0x7CFAFF or 0x43C000 <= addr <= 0x43CFFF
        assert aircot.icao_in_known_range(addr, "MIL") == (expected == "MIL")
        assert aircot.is_civ(addr) == (expected == "CIV" or nested)
        if expected:
            assert aircot.adsb_to_cot_type(addr) == (
                "a-f-A-M" if expected == "MIL" else "a-n-A-C"
            )


def test_range_lists_are_independent() -> None:
    civ = ["US-CIV", "CAN-CIV", "NZ-CIV", "AUS-CIV", "UK-CIV"]
    assert aircot.get_civ() == civ
    aircot.get_icao_range().clear()
    assert aircot.get_icao_range() == civ
    assert aircot.get_icao_range("mil") == [
        "US-MIL",
        "CAN-MIL",
        "NZ-MIL",
        "AUS-MIL",
        "UK-MIL",
    ]
    assert aircot.get_icao_range("FOO") == []
    assert not aircot.icao_in_known_range(0xA00000, None)


def test_range_helpers_preserve_unmatched_defaults() -> None:
    assert aircot.set_neutral_civ(0xC80000) == ("n", "C")
    assert aircot.set_neutral_civ(0xC87F00) == ("u", "")
    assert aircot.set_neutral_civ(0x4D0223) == ("u", "")
    assert aircot.set_friendly_mil(0xC87F00) == ("f", "M")
    assert aircot.set_friendly_mil(0xC80000) == ("u", "")
    assert aircot.set_friendly_mil(None, "h", "X") == ("h", "X")
    assert aircot.set_neutral_civ(None, "h", "X") == ("h", "X")


@pytest.mark.parametrize(
    ("addr", "expected"),
    [(0x898FFF, "."), (0x899000, "n"), (0x8993FF, "n"), (0x899400, ".")],
)
def test_taiwan(addr: int, expected: str) -> None:
    assert aircot.is_tw(addr, ".") == expected


@pytest.mark.parametrize(
    ("addr", "country"),
    [
        ("003FFF", None),
        ("004000", "Zimbabwe"),
        ("0043FF", "Zimbabwe"),
        ("004400", None),
        ("E40000", "Brazil"),
        ("201000", "Namibia"),
        ("201400", "Reserved (ICAO AFI Region)"),
        ("500000", "San Marino"),
        ("5003FF", "San Marino"),
        ("500400", "Reserved (ICAO EUR/NAT Region)"),
        ("600000", "Armenia"),
        ("680000", "Bhutan"),
        ("900000", "Marshall Islands"),
        ("F09000", "ICAO (special use)"),
        ("FFFFFF", "Reserved (ICAO future use)"),
    ],
)
def test_country_lookup(addr: str, country: str | None) -> None:
    assert aircot.lookup_country(addr) == country


def test_all_country_edges_against_linear_search() -> None:
    """Check the binary search against the narrowest matching allocation."""
    rows = json.loads(Path(aircot.DEFAULT_COUNTRIES_FILE).read_text(encoding="utf-8"))
    ranges = [
        (int(row["start"], 16), int(row["end"], 16), row["country"]) for row in rows
    ]
    assert ranges
    edges = {
        bound + delta
        for start, end, _ in ranges
        for bound in (start, end)
        for delta in (-1, 0, 1)
    }
    for addr in edges:
        matches = [
            (end - start, name) for start, end, name in ranges if start <= addr <= end
        ]
        expected = min(matches)[1] if matches else None
        assert aircot.lookup_country(addr) == expected, hex(addr)


@pytest.mark.parametrize(
    "addr", ["000000", "200000", "4D2400", "F00000", "F09000", "FFFFFF"]
)
def test_reserved_is_not_neutral(addr: str) -> None:
    assert aircot.is_known_country_icao(addr, ".") == "."
    assert aircot.adsb_to_cot_type(addr) == "a-u-A-C"


def test_country_file_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "countries"
    assert _countries._load_ranges(path) == ([], [])
    path.write_bytes(b"start,end,country\n004000,0043FF,Caf\xe9\ninvalid,004000,Bad\n")
    monkeypatch.setattr(_countries, "_TABLES", _countries._load_ranges(path))
    assert aircot.lookup_country(0x4000) == "Café"
    path.write_text(
        json.dumps([None, {}, {"start": "FFFFFF", "end": "000000", "country": "Bad"}])
    )
    assert _countries._load_ranges(path) == ([], [])
    path.write_text("{}")
    assert _countries._load_ranges(path) == ([], [])


@pytest.mark.parametrize(
    "addr", [b" ae26bb ", "AE26BB", "~ae26bb", "0xAe26Bb", 0xAE26BB]
)
def test_address_forms(addr: Code) -> None:
    assert aircot.adsb_to_cot_type(addr, b"a7") == "a-f-A-M-H"


@pytest.mark.parametrize(
    "addr",
    [
        None,
        "",
        " ",
        "bad",
        "ABCDE",
        "A000000",
        "AE~26BB",
        "~~AE26BB",
        "0x~AE26BB",
        "-000001",
        "+12345",
        "A_0000",
        "Ａ00000",
        "１２３４５６",
        "zzzzzz",
        b"\xff00000",
        b"\0AE26BB",
        -1,
        0x1000000,
        True,
    ],
)
def test_bad_address_preserves_independent_hints(addr: Code) -> None:
    assert aircot.lookup_country(addr) is None
    assert not aircot.is_civ(addr)
    assert not aircot.icao_in_known_range(addr, "MIL")
    assert aircot.adsb_to_cot_type(addr) == "a-u-A-C"
    assert aircot.adsb_to_cot_type(addr, "A3", b" ual2153 ") == "a-n-A-C-F"


@pytest.mark.parametrize(
    ("value", "key"),
    [
        (0, "000000"),
        (1, "000001"),
        (0x4000, "004000"),
        (0xFFFFFF, "FFFFFF"),
        (None, ""),
        (-1, ""),
        (0x1000000, ""),
        (True, ""),
    ],
)
def test_hex_conversion(value: int | None, key: str) -> None:
    assert aircot.icao_int_to_hex(value) == key
