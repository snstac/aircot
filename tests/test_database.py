"""Offline fixtures for receiver databases and the packaged aircraft records."""

import json
from pathlib import Path

import pytest

import aircot
from aircot._database import KnownDatabase


@pytest.fixture(
    scope="module", params=["cotdb.txt", "cotdb.json", "cotdb_indexed.json"]
)
def bundled(request: pytest.FixtureRequest) -> KnownDatabase:
    return aircot.read_known_craft(
        Path(aircot.DEFAULT_COTDB_FILE).with_name(request.param)
    )


@pytest.mark.parametrize(
    ("address", "reg", "cot"),
    [
        ("010070", "SU-BGM", "a-u-A-M-F-U-L"),  # Government
        ("0ac3d4", "PNC-0242", "a-f-A-C-F"),  # Police
        ("e49555", "FAB3604", "a-f-A-M-F-U-L"),  # Military
        ("020038", "CN-AOJ", "a-f-A-M-F-C-M"),
    ],
)
def test_packaged_aircraft(
    bundled: KnownDatabase, address: str, reg: str, cot: str
) -> None:
    row = aircot.get_known_craft(bundled, address)
    assert row["REG"] == reg
    assert row["COT"] == cot
    assert aircot.get_known_craft(bundled, reg=reg.lower()) == row
    assert aircot.set_cot_type(address, "B6", "C6540", row) == cot


def test_known_le_uas(bundled: KnownDatabase) -> None:
    row = aircot.get_known_craft(bundled, "497022", "SU-BGM")
    assert row["ICONTYPE"] == "LE_UAS"
    assert aircot.set_cot_type("497022", "A7", "C6604", row) == "a-f-A-M-F-Q-R"
    assert not aircot.get_known_craft(bundled, reg="unknown")
    assert aircot.get_known_craft(bundled, "ZZZZZZ", "su-bas")["COT"] == "a-u-A-M-F-C-M"


@pytest.fixture
def mixed_csv(tmp_path: Path) -> KnownDatabase:
    path = tmp_path / "aircraft.csv"
    path.write_bytes(
        b'\xef\xbb\xbf# Example\r\n\r\n#"hexid","registration","CoT type","callsign"\r\n'
        b'004000,N1,a-f-A-M,"Caf\xe9, One"\r\n'
        b"# Ignore this line\r\n"
        b"ae26bb, N2 ,a-n-A-C,Z\xc3\xbcrich,extra\r\n"
        b"nothex, ZX-9 ,a-u-A-C\r\n"
        b"000000\r\n"
        b",,ignored,unidentified\r\n"
        b"bad,unknown,ignored,invalid\r\n"
    )
    return aircot.read_known_craft(path)


def test_csv_mixed_encoding(mixed_csv: KnownDatabase) -> None:
    assert len(mixed_csv["rows"]) == 4
    assert set(mixed_csv["hex_index"]) == {"004000", "AE26BB", "000000"}
    assert set(mixed_csv["reg_index"]) == {"N1", "N2", "ZX-9"}
    assert aircot.get_known_craft(mixed_csv, 0)["CALLSIGN"] == ""
    first = aircot.get_known_craft(mixed_csv, b" ~004000 ", "N2")
    assert first["CALLSIGN"] == "Café, One"
    assert aircot.get_known_craft(mixed_csv, 0x4000) == first
    assert aircot.get_known_craft(mixed_csv, "FFFFFF", b" n2 ")["CALLSIGN"] == "Zürich"
    assert aircot.get_known_craft(mixed_csv, "nothex", "zx-9")["COT"] == "a-u-A-C"
    assert aircot.get_known_craft(mixed_csv, "nothex") == {}
    assert aircot.get_known_craft(mixed_csv, reg="N99999") == {}
    assert aircot.get_known_craft(mixed_csv) == {}


def test_plain_header_and_duplicates(tmp_path: Path) -> None:
    path = tmp_path / "aircraft.txt"
    path.write_text(
        "icao,tail,cottype,,#note\nABCDEF,N1,old\nabcdef,N2,new\n123456,n1,last\n"
    )
    db = aircot.read_known_craft(str(path))
    assert len(db["rows"]) == 3
    assert aircot.get_known_craft(db, "ABCDEF", "N1") == {
        "HEX": "abcdef",
        "REG": "N2",
        "COT": "new",
    }
    assert aircot.get_known_craft(db, reg="N1")["COT"] == "last"


@pytest.mark.parametrize("nested", [True, False])
def test_json_aliases_and_null_fields(tmp_path: Path, nested: bool) -> None:
    path = tmp_path / "db.JSON"
    rows: list[object] = [
        None,
        "oops",
        {},
        {"hex": [], "reg": {}},
        {"hex": False, "reg": None},
        {"hex": 0, "reg": None, "type_cot": "a-f-A-M"},
        {"ICAO": None, "Tail": " 46+54 ", "TYPE": None},
        {"HEXID": " 004000 ", "Registration": "N1", "CoT Type": "a-n-A-C", "other": 1},
    ]
    path.write_text(
        json.dumps({"aircraft": rows} if nested else rows), encoding="utf-8-sig"
    )
    db = aircot.read_known_craft(path)
    assert len(db["rows"]) == 3
    assert aircot.get_known_craft(db, "000000")["COT"] == "a-f-A-M"
    assert aircot.get_known_craft(db, reg="46+54")["TYPE"] is None
    assert aircot.get_known_craft(db, "0x004000")["OTHER"] == 1
    assert aircot.get_known_craft(db, reg="n1")["COT"] == "a-n-A-C"


@pytest.mark.parametrize(
    "payload", ["null", "{}", '{"aircraft":null}', '{"123456":[],"bad":[1]}']
)
def test_unusable_json_records(tmp_path: Path, payload: str) -> None:
    path = tmp_path / "db.json"
    path.write_text(payload)
    assert aircot.read_known_craft(path) == {
        "rows": [],
        "hex_index": {},
        "reg_index": {},
    }


def test_unreadable_files_are_not_silent_misses(tmp_path: Path) -> None:
    path = tmp_path / "db.json"
    with pytest.raises(FileNotFoundError):
        aircot.read_known_craft(path)
    path.write_text("[")
    with pytest.raises(json.JSONDecodeError):
        aircot.read_known_craft(path)


def test_missing_and_malformed_indexes() -> None:
    assert aircot.get_known_craft(None, "004000") == {}
    assert (
        aircot.get_known_craft({"hex_index": None, "reg_index": []}, "004000", "N1")
        == {}
    )
    db = {"hex_index": {"004000": "bad"}, "reg_index": {"N1": {"REG": "N1"}}}
    assert aircot.get_known_craft(db, "004000", "n1") == {"REG": "N1"}
