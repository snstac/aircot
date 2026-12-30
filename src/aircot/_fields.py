"""Shared normalization for receiver fields and known-aircraft indexes."""

import re
from typing import TypeAlias

Text: TypeAlias = str | bytes | None
Code: TypeAlias = Text | int


def decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("iso-8859-1")


def text(value: object) -> str:
    """Do not turn missing fields, booleans or containers into identifiers."""
    if isinstance(value, bytes):
        value = decode(value)
    if not isinstance(value, str):
        return ""
    value = value.strip()
    return value if value.isprintable() else ""


def address(value: object) -> int | None:
    """Parse a 24-bit address, allowing one leading receiver marker or 0x."""
    if isinstance(value, int) and not isinstance(value, bool):
        return int(value) if 0 <= value <= 0xFFFFFF else None
    match = re.fullmatch(r"(?:~|0[xX])?([0-9a-fA-F]{6})", text(value))
    return int(match[1], 16) if match else None


def hex_key(value: object) -> str:
    number = address(value)
    return "" if number is None else f"{number:06X}"


def registration(value: object) -> str:
    key = text(value).upper()
    return "" if key in {"UNKNOWN", "N/A", "NONE", "NULL", "-"} else key
