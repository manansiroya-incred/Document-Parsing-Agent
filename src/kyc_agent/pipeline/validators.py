from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def normalize_digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def normalize_pan(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def is_valid_pan(pan: str) -> bool:
    return bool(PAN_REGEX.match(normalize_pan(pan)))

def normalize_name(name: str) -> str:
    """
    Normalizes names for comparison/scoring (not for display).
    - uppercase
    - collapse whitespace
    - drop punctuation
    """
    if not name:
        return ""
    s = str(name).upper()
    s = re.sub(r"[^A-Z ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


# Verhoeff (Aadhaar checksum)
_verhoeff_d = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_verhoeff_p = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]
_verhoeff_inv = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff_check(num: str) -> bool:
    n = normalize_digits(num)
    if len(n) != 12:
        return False
    c = 0
    for i, item in enumerate(reversed(n)):
        c = _verhoeff_d[c][_verhoeff_p[i % 8][int(item)]]
    return c == 0


def verhoeff_compute_check_digit(num_without_check: str) -> str:
    """
    Computes Verhoeff check digit for a number string (digits only).
    Useful for generating non-PII valid test numbers.
    """
    n = normalize_digits(num_without_check)
    c = 0
    for i, item in enumerate(reversed(n)):
        c = _verhoeff_d[c][_verhoeff_p[(i + 1) % 8][int(item)]]
    return str(_verhoeff_inv[c])


def is_valid_aadhaar(aadhaar: str) -> bool:
    n = normalize_digits(aadhaar)
    if len(n) != 12:
        return False
    if n[0] in {"0", "1"}:
        return False
    return verhoeff_check(n)


@dataclass
class DateParts:
    dd: Optional[int] = None
    mm: Optional[int] = None
    yyyy: Optional[int] = None


def normalize_dob_to_ddmmyyyy(text: str) -> Optional[str]:
    """
    Returns normalized DOB as DD-MM-YYYY or year-only as --/--/YYYY.
    Accepts formats like:
      14-05-1990, 14/05/1990, 1990/05/14, 1990-05-14
    """
    if not text:
        return None

    t = str(text).strip()

    # Year-only explicit patterns (reject 1947 - UIDAI helpline number)
    m = re.search(r"\b(19\d{2}|20[0-2]\d)\b", t)
    if m and not re.search(r"\b\d{1,2}[-/\.]\d{1,2}[-/\.](19\d{2}|20[0-2]\d)\b", t):
        year = m.group(1)
        if year == "1947":
            return None
        return f"--/--/{year}"

    # DMY
    m = re.search(r"\b(\d{1,2})[-/\.](\d{1,2})[-/\.](19\d{2}|20[0-2]\d)\b", t)
    if m:
        dd, mm, yyyy = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= dd <= 31 and 1 <= mm <= 12:
            return f"{dd:02d}-{mm:02d}-{yyyy:04d}"

    # YMD
    m = re.search(r"\b(19\d{2}|20[0-2]\d)[-/\.](\d{1,2})[-/\.](\d{1,2})\b", t)
    if m:
        yyyy, mm, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= dd <= 31 and 1 <= mm <= 12:
            return f"{dd:02d}-{mm:02d}-{yyyy:04d}"

    return None

