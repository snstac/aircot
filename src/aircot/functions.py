#!/usr/bin/env python3
# functions.py from https://github.com/snstac/aircot
#
# Copyright Sensors & Signals LLC https://www.snstac.com
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

"""Classify ADS-B aircraft and format TAK event fields."""

import math
import re
from collections.abc import Mapping

from ._countries import lookup_country as lookup_country
from ._database import get_known_craft as get_known_craft
from ._database import read_known_craft as read_known_craft
from ._fields import Code, Text, address, hex_key, text
from .constants import DEFAULT_COT_VAL, DEFAULT_HEX_RANGES, DOMESTIC_US_AIRLINES

__author__ = "Greg Albrecht <gba@snstac.com>"
__copyright__ = "Copyright Sensors & Signals LLC https://www.snstac.com"
__license__ = "Apache License, Version 2.0"

_RANGES = {
    kind: tuple(key for key in DEFAULT_HEX_RANGES if key.endswith(f"-{kind}"))
    for kind in ("CIV", "MIL")
}
_AIRLINES = tuple(DOMESTIC_US_AIRLINES)


def get_icao_range(range_type: Text = "CIV") -> list[str]:
    """Return a fresh list so callers cannot change future lookups."""
    return list(_RANGES.get(text(range_type).upper(), ()))


def icao_in_known_range(icao_int: Code, range_type: Text = "CIV") -> bool:
    """Test inclusive membership; UK and Australian military blocks nest in CIV."""
    number = address(icao_int)
    if number is None:
        return False
    for key in _RANGES.get(text(range_type).upper(), ()):
        bounds = DEFAULT_HEX_RANGES[key]
        if bounds["start"] <= number <= bounds["end"]:
            return True
    return False


def set_friendly_mil(
    icao: Code, attitude: str = "u", affil: str = ""
) -> tuple[str, str]:
    """Set friendly military affiliation for a configured military address."""
    return ("f", "M") if icao_in_known_range(icao, "MIL") else (attitude, affil)


def set_neutral_civ(
    icao: Code, attitude: str = "u", affil: str = ""
) -> tuple[str, str]:
    """Set neutral civilian affiliation for a configured civilian address."""
    return ("n", "C") if icao_in_known_range(icao) else (attitude, affil)


def is_known_country_icao(icao: Code, attitude: str = "u") -> str:
    """Reserved and temporary allocations alone are not evidence of nationality."""
    country = lookup_country(icao)
    if country and not country.startswith(("Reserved", "ICAO (")):
        return "n"
    return attitude


def get_civ() -> list[str]:
    """Return the configured civilian range names."""
    return get_icao_range()


def is_civ(icao: Code) -> bool:
    """Test raw civilian range membership, not final affiliation."""
    return icao_in_known_range(icao)


def is_tw(icao: Code, attitude: str = "u") -> str:
    """Set neutral attitude for the Taiwan allocation."""
    number = address(icao)
    return "n" if number is not None and 0x899000 <= number <= 0x8993FF else attitude


def set_domestic_us(flight: Text = None, attitude: str = "u") -> str:
    """Recognize a domestic airline prefix on an ASCII flight identifier."""
    value = text(flight)
    if re.fullmatch("[A-Za-z0-9]{3,8}", value) and value.upper().startswith(_AIRLINES):
        return "n"
    return attitude


def dolphin(flight: Text = None, affil: Text = None) -> bool:
    """Recognize military USCG Dolphin flight IDs such as C6540 and C61234."""
    return text(affil).upper() == "M" and bool(
        re.fullmatch(r"[Cc]6[0-9]{3,4}", text(flight))
    )


def is_dolphin(affil: Text, cot_type: Text, flight: Text) -> str:
    """Refine only an unspecified or rotary-wing military track to a CSAR icon."""
    current = text(cot_type)
    if dolphin(flight, affil) and re.fullmatch(r"a-.-A-M(?:-H)?", current):
        return "a-f-A-M-H-H"
    return current


# Parallel DO-260B category and GDL90 emitter codes. Unmapped codes keep the base.
_EMITTERS = {
    "A1": 1,
    "A2": 2,
    "A3": 3,
    "A4": 4,
    "A5": 5,
    "A6": 6,
    "A7": 7,
    "B1": 9,
    "B2": 10,
    "B6": 14,
    "B7": 15,
    "C1": 17,
    "C2": 18,
    "C3": 19,
    "C4": 20,
}


def _emitter(category: object) -> int | None:
    if isinstance(category, int) and not isinstance(category, bool):
        return int(category)
    code = text(category).upper()
    if re.fullmatch("[0-9]{1,2}", code):
        return int(code)
    return _EMITTERS.get(code)


def cot_type_from_category(
    category: Code, attitude: Text, affil: Text, cot_type: Text = None
) -> tuple[str, str]:
    """Return a CoT icon and its affiliation, retaining the base for unknown codes."""
    side = text(attitude) or "u"
    group = text(affil) or "C"
    base = f"a-{side}-A-{group}"
    match _emitter(category):
        case 1 | 2 | 3 | 4 | 5 | 9:  # Fixed wing or glider
            return f"{base}-F", group
        case 6:  # High performance and UAS require military 2525B icons.
            return f"a-{side}-A-M-F-F", "M"
        case 7:
            return f"{base}-H", group
        case 10:
            return f"{base}-L", group
        case 14:
            return f"a-{side}-A-M-F-Q", "M"
        case 15:
            return f"a-{side}-P-{group}", group
        case 17 | 18:
            return "a-.-G-E-V-C-U", group
        case 19 | 20:
            return f"a-{side}-G-I-U-T-com-tow", group
        case _:
            return text(cot_type) or base, group


def adsb_to_cot_type(icao: Code, category: Code = None, flight: Text = None) -> str:
    """Classify a track, preserving independent hints when the address is invalid."""
    number = address(icao)
    attitude, affil = set_friendly_mil(number, "u", "C")
    if affil != "M":
        attitude = set_domestic_us(flight)
        attitude = is_tw(number, attitude)
        attitude, affil = set_neutral_civ(number, attitude, affil)
        attitude = is_known_country_icao(number, attitude)
    cot_type, _ = cot_type_from_category(category, attitude, affil)
    # Icon requirements (e.g. B6) are not evidence of military ownership.
    return is_dolphin(affil, cot_type, flight)


def _convert(value: float | Text, factor: float) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float, str, bytes)):
        return DEFAULT_COT_VAL
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return DEFAULT_COT_VAL
    return str(number * factor) if number and math.isfinite(number) else DEFAULT_COT_VAL


def get_hae(alt_geom: float | Text = 0.0) -> str:
    """Convert geometric altitude in feet to meters, retaining the zero sentinel."""
    return _convert(alt_geom, 0.3048)


def get_speed(gs: float | Text = 0.0) -> str:
    """Convert knots to meters per second, retaining the zero sentinel."""
    return _convert(gs, 0.514444)


def _field(craft: Mapping[str, object] | None, key: str) -> str:
    return text(craft.get(key)) if isinstance(craft, Mapping) else ""


def set_name_callsign(
    icao: Code,
    reg: Text = None,
    craft_type: Text = None,
    flight: Text = None,
    known_craft: Mapping[str, object] | None = None,
) -> tuple[str, str]:
    """Prefer a known callsign, then flight, registration and finally ICAO."""
    identifier = (hex_key(icao) if isinstance(icao, int) else text(icao)) or "UNKNOWN"
    known = _field(known_craft, "CALLSIGN")
    name = known or f"ICAO-{identifier}"
    flight_id, tail, model = text(flight).upper(), text(reg), text(craft_type)
    if known:
        callsign = known
    elif tail and model:
        callsign = "-".join(filter(None, (flight_id, tail, model)))
    else:
        callsign = flight_id or tail or name
    return name, f"{callsign} ({identifier})"


_TYPE_CODES = {"FIXED WING": "1", "HELICOPTER": "7", "UAS": "14", "UAV": "14"}
_LE_ICONS = {"LE_FIXED_WING": "1", "LE_ROTOR": "7", "LE_UAS": "14"}


def set_category(
    category: Code, known_craft: Mapping[str, object] | None = None
) -> Code:
    """Use a known type or LE icon hint unless the record specifies CoT directly."""
    if _field(known_craft, "COT"):
        return category
    raw = known_craft.get("TYPE") if isinstance(known_craft, Mapping) else None
    kind = text(raw).upper()
    if kind in _TYPE_CODES:
        return _TYPE_CODES[kind]
    emitter = _emitter(raw)
    if emitter in _EMITTERS.values():
        return kind or str(emitter)
    # A model name like "Bell 206" must not discard a usable emitter code.
    return _LE_ICONS.get(_field(known_craft, "ICONTYPE").upper(), category)


def set_cot_type(
    icao_hex: Code,
    category: Code,
    flight: Text,
    known_craft: Mapping[str, object] | None,
) -> str:
    """An explicit known-aircraft CoT overrides address, category and callsign."""
    return _field(known_craft, "COT") or adsb_to_cot_type(
        icao_hex, set_category(category, known_craft), flight
    )


def icao_int_to_hex(addr: int | None) -> str:
    """Return six uppercase hex digits, or an empty key for an invalid address."""
    return hex_key(addr)
