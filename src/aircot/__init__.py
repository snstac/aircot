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

"""Aircraft classifier for TAK."""

from .constants import (
    DEFAULT_COT_STALE,
    DEFAULT_COTDB_FILE,
    DEFAULT_COUNTRIES_FILE,
    ISO_8601_UTC,
    LOG_FORMAT,
    LOG_LEVEL,
)
from .functions import (
    adsb_to_cot_type,
    cot_type_from_category,
    dolphin,
    get_civ,
    get_hae,
    get_icao_range,
    get_known_craft,
    get_speed,
    icao_in_known_range,
    icao_int_to_hex,
    is_civ,
    is_dolphin,
    is_known_country_icao,
    is_tw,
    lookup_country,
    read_known_craft,
    set_category,
    set_cot_type,
    set_domestic_us,
    set_friendly_mil,
    set_name_callsign,
    set_neutral_civ,
)

__all__ = [
    "DEFAULT_COTDB_FILE",
    "DEFAULT_COT_STALE",
    "DEFAULT_COUNTRIES_FILE",
    "ISO_8601_UTC",
    "LOG_FORMAT",
    "LOG_LEVEL",
    "adsb_to_cot_type",
    "cot_type_from_category",
    "dolphin",
    "get_civ",
    "get_hae",
    "get_icao_range",
    "get_known_craft",
    "get_speed",
    "icao_in_known_range",
    "icao_int_to_hex",
    "is_civ",
    "is_dolphin",
    "is_known_country_icao",
    "is_tw",
    "lookup_country",
    "read_known_craft",
    "set_category",
    "set_cot_type",
    "set_domestic_us",
    "set_friendly_mil",
    "set_name_callsign",
    "set_neutral_civ",
]
