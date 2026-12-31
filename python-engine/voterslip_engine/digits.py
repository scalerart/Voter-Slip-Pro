"""Locale-safe Bengali digit normalization for voter geography fields."""
from __future__ import annotations

_EN_TO_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_BN_TO_EN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def bengali_digits(value: object) -> str:
    """Return text with every ASCII digit rendered as a Bengali digit."""
    return str(value or "").translate(_EN_TO_BN)


def ascii_digits(value: object) -> str:
    """Return text with Bengali digits converted to ASCII for numeric parsing."""
    return str(value or "").translate(_BN_TO_EN)
