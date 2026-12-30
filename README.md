![ATAK screenshot with PyTAK logo.](https://aircot.readthedocs.io/en/latest/media/atak_screenshot_with_pytak_logo-x25.png)

# Classify Aircraft in TAK

AirCOT classifies aircraft within the Team Awareness Kit (TAK) ecosystem.

## Classification

Pass a 24-bit integer or six hexadecimal digits as text or bytes. A single
leading `~` or `0x` is accepted. Invalid or missing addresses do not match
a range; independent flight and category hints still apply. With no usable
hints, the result is `a-u-A-C`.

```python
import aircot

db = aircot.read_known_craft(aircot.DEFAULT_COTDB_FILE)
craft = aircot.get_known_craft(db, icao_hex="010070", reg="SU-BGM")
cot = aircot.set_cot_type("010070", "A3", None, craft)
assert cot == "a-u-A-M-F-U-L"
```

- Known aircraft match by address first, then by case-insensitive registration.
  The last row wins per duplicate key. CSV input accepts UTF-8 (including BOM)
  and falls back to ISO-8859-1 per line.
- An explicit `COT` wins, including for government and police records. Otherwise
  a recognized `TYPE` precedes an LE icon hint, then the received category.
  Operator names alone do not establish affiliation.
- Military ranges take priority over overlapping civilian ranges. Reserved
  allocations alone do not imply neutrality. A military-style UAV or fast-jet
  icon does not make the track friendly. A Dolphin callsign only refines a
  military track with an unspecified or rotary-wing icon.

## Development

Use Python 3.11, 3.12 or 3.13. In a virtual environment, run
`python -m pip install -e '.[test]'`, then `make check` for Ruff lint and
format checks, strict mypy and offline pytest.

## Used By

- **[ADSBCOT](https://github.com/snstac/adsbcot)** - Monitors and analyzes aviation surveillance data via TAK
- **[AirTAK](https://www.snstac.com/airtak)** - Low SWaP-C device for monitoring and analyzing aviation surveillance data via TAK

## Documentation

[Read the full documentation](https://aircot.rtfd.io)

## Copyright & License

Copyright Sensors & Signals LLC https://www.snstac.com

Licensed under the Apache License, Version 2.0 (the "License").
You may obtain a copy of the License at http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the License for the specific language governing permissions and limitations under the License.

* [TAK-ADSB-ID](https://github.com/sgofferj/TAK-ADSB-ID) is licensed under the Attribution-ShareAlike 4.0 International license.
