#!/usr/bin/env python3
#
# Copyright Sensors & Signals LLC https://www.snstac.com
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

"""Public classifier contracts, including competing hints and malformed fields."""

import logging
import runpy

import pytest

import aircot
from aircot._fields import Code, Text

__author__ = "Greg Albrecht W2GMD <oss@undef.net>"
__copyright__ = "Copyright 2022 Greg Albrecht"
__license__ = "Apache License, Version 2.0"


@pytest.mark.parametrize(
    ("category", "emitter", "expected", "group"),
    [
        ("A1", 1, "a-n-A-C-F", "C"),
        ("A2", 2, "a-n-A-C-F", "C"),
        ("A3", 3, "a-n-A-C-F", "C"),
        ("A4", 4, "a-n-A-C-F", "C"),
        ("A5", 5, "a-n-A-C-F", "C"),
        ("A6", 6, "a-n-A-M-F-F", "M"),
        ("A7", 7, "a-n-A-C-H", "C"),
        ("B1", 9, "a-n-A-C-F", "C"),
        ("B2", 10, "a-n-A-C-L", "C"),
        ("B6", 14, "a-n-A-M-F-Q", "M"),
        ("B7", 15, "a-n-P-C", "C"),
        ("C1", 17, "a-.-G-E-V-C-U", "C"),
        ("C2", 18, "a-.-G-E-V-C-U", "C"),
        ("C3", 19, "a-n-G-I-U-T-com-tow", "C"),
        ("C4", 20, "a-n-G-I-U-T-com-tow", "C"),
    ],
)
def test_emitter_aliases(
    category: str, emitter: int, expected: str, group: str
) -> None:
    codes: tuple[Code, ...] = (
        category,
        f" {category.lower()} ".encode(),
        emitter,
        str(emitter),
    )
    for code in codes:
        assert aircot.cot_type_from_category(code, b"n", b"C") == (expected, group)
        assert aircot.adsb_to_cot_type("a61d00", code, "UAL2153") == expected


@pytest.mark.parametrize(
    "code",
    [
        None,
        "",
        " ",
        "??",
        b"\xff",
        True,
        -1,
        0,
        8,
        11,
        12,
        13,
        16,
        21,
        22,
        23,
        39,
        "A0",
        "B0",
        "B3",
        "B4",
        "B5",
        "C0",
        "C5",
        "C6",
        "C7",
        "D0",
        "D6",
        "D7",
    ],
)
def test_unmapped_category(code: Code) -> None:
    assert aircot.cot_type_from_category(code, None, None) == ("a-u-A-C", "C")
    assert aircot.cot_type_from_category(code, "u", "C", "custom") == ("custom", "C")
    assert aircot.adsb_to_cot_type("AE26BB", code) == "a-f-A-M"


@pytest.mark.parametrize(
    ("icao", "category", "flight", "expected"),
    [
        (0x4D0223, "1", "SVW20E", "a-n-A-C-F"),
        ("ae26bb", None, "C6604", "a-f-A-M-H-H"),
        ("ae26bb", "A7", b" c61234 ", "a-f-A-M-H-H"),
        ("ae26bb", "A3", "C6604", "a-f-A-M-F"),
        ("ae26bb", "B6", "C6604", "a-f-A-M-F-Q"),
        ("ae26bb", "C2", "C6604", "a-.-G-E-V-C-U"),
        ("ae26bb", "A6", "UAL2153", "a-f-A-M-F-F"),
        ("43c001", "A7", "UAL2153", "a-f-A-M-H"),
        ("a00000", "A7", "C6604", "a-n-A-C-H"),
        ("a00000", "B6", "C6604", "a-n-A-M-F-Q"),
        ("a00000", "A6", "C6604", "a-n-A-M-F-F"),
        (None, "B6", "C6604", "a-u-A-M-F-Q"),
        (None, None, "POLICE", "a-u-A-C"),
        (None, None, "GOV123", "a-u-A-C"),
    ],
)
def test_precedence(icao: Code, category: Code, flight: Text, expected: str) -> None:
    assert aircot.adsb_to_cot_type(icao, category, flight) == expected


@pytest.mark.parametrize(
    "flight", [None, "", "C6", "C6FOO", "C612345", "C6１２３", b"C6\xff12"]
)
def test_dolphin_requires_numeric_suffix(flight: Text) -> None:
    assert not aircot.dolphin(flight, "M")


def test_flight_normalization() -> None:
    assert aircot.dolphin("C61234", "M")
    assert aircot.dolphin(b" c6540 ", b"m")
    assert not aircot.dolphin("C6540", "C")
    assert not aircot.dolphin("C6540")
    assert aircot.set_domestic_us(b" ual2153 ", ".") == "n"
    assert aircot.set_domestic_us("SA123", ".") == "."
    assert aircot.set_domestic_us(b"UAL\xff", ".") == "."
    assert aircot.set_domestic_us("UAL-1", ".") == "."
    assert aircot.set_domestic_us("UAL123456", ".") == "."


@pytest.mark.parametrize(
    ("reg", "model", "flight", "callsign"),
    [
        (None, None, None, "ICAO-icao123"),
        ("reg123", None, None, "reg123"),
        ("reg123", "craft_type123", None, "reg123-craft_type123"),
        ("reg123", "craft_type123", "flight123", "FLIGHT123-reg123-craft_type123"),
        (None, None, "flight123", "FLIGHT123"),
        (" tail ", None, b" flight ", "FLIGHT"),
        (" tail ", b" model ", b" ", "tail-model"),
        (" ", "model", "\x00", "ICAO-icao123"),
    ],
)
def test_callsign_fallbacks(
    reg: Text, model: Text, flight: Text, callsign: str
) -> None:
    assert aircot.set_name_callsign(
        "icao123", reg, model, flight, {"CALLSIGN": None}
    ) == ("ICAO-icao123", f"{callsign} (icao123)")


def test_name_overrides() -> None:
    assert aircot.set_name_callsign(
        0x4000, "N1", "C172", "ABC", {"CALLSIGN": b" Caf\xe9 "}
    ) == ("Café", "Café (004000)")
    assert aircot.set_name_callsign(None) == ("ICAO-UNKNOWN", "ICAO-UNKNOWN (UNKNOWN)")
    assert aircot.set_name_callsign(
        b" ABCDEF ", flight="abc", known_craft={"CALLSIGN": " "}
    ) == ("ICAO-ABCDEF", "ABC (ABCDEF)")


@pytest.mark.parametrize(
    ("hint", "expected"),
    [
        ({"TYPE": " fixed wing "}, "1"),
        ({"TYPE": "Helicopter"}, "7"),
        ({"TYPE": "uas"}, "14"),
        ({"TYPE": b" UAV "}, "14"),
        ({"TYPE": "b2"}, "B2"),
        ({"TYPE": "7"}, "7"),
        ({"TYPE": 14}, "14"),
        ({"TYPE": "Bell 206", "ICONTYPE": "LE_ROTOR"}, "7"),
        ({"ICONTYPE": "LE_FIXED_WING"}, "1"),
        ({"ICONTYPE": "LE_UAS"}, "14"),
        ({"TYPE": "UAV", "ICONTYPE": "LE_ROTOR"}, "14"),
        ({"TYPE": None}, 3),
        ({"TYPE": []}, 3),
        ({"TYPE": "Bell 206"}, 3),
        ({"COT": "a-f-A-C-H", "TYPE": "UAS"}, 3),
        (None, 3),
    ],
)
def test_known_category(hint: dict[str, object] | None, expected: Code) -> None:
    assert aircot.set_category(3, hint) == expected


def test_cot_override_and_invalid_hints() -> None:
    assert (
        aircot.set_cot_type("ae26bb", 14, "C6540", {"COT": b" a-u-A-C-H "})
        == "a-u-A-C-H"
    )
    assert (
        aircot.set_cot_type("ae26bb", 7, "C6540", {"TYPE": "UAV", "COT": " "})
        == "a-f-A-M-F-Q"
    )
    assert aircot.set_cot_type(None, 7, None, {"COT": [], "TYPE": None}) == "a-u-A-C-H"
    assert aircot.set_cot_type(None, None, None, None) == "a-u-A-C"


@pytest.mark.parametrize(
    "value",
    [None, "", "bad", b"\xff", True, 0, "0", float("nan"), float("inf"), 10**500],
)
def test_measurement_sentinels(value: float | Text) -> None:
    assert aircot.get_hae(value) == "9999999.0"
    assert aircot.get_speed(value) == "9999999.0"


def test_measurement_conversions() -> None:
    assert aircot.get_hae(38650) == "11780.52"
    assert aircot.get_speed(79.5) == "40.898298000000004"
    assert aircot.get_hae("-100") == "-30.48"
    assert aircot.get_speed(b"1") == "0.514444"


@pytest.mark.parametrize(
    ("debug", "expected"), [("", logging.INFO), ("1", logging.DEBUG)]
)
def test_log_configuration(
    monkeypatch: pytest.MonkeyPatch, debug: str, expected: int
) -> None:
    monkeypatch.setenv("DEBUG", debug)
    config = runpy.run_path(aircot.constants.__file__)
    assert config["LOG_LEVEL"] == expected
    assert isinstance(config["LOG_FORMAT"], logging.Formatter)
