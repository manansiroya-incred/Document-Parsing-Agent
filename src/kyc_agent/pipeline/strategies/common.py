from __future__ import annotations

import re
from typing import Optional

from kyc_agent.ocr.base import OCRResult
from kyc_agent.pipeline.validators import normalize_dob_to_ddmmyyyy


def extract_dob_from_text(text: str) -> Optional[str]:
    return normalize_dob_to_ddmmyyyy(text)


def extract_name_heuristic(ocr: OCRResult) -> Optional[str]:
    """
    Lightweight heuristic: choose a shortish alphabetic line that isn't a header.
    """
    headers = {"government", "india", "unique", "identification", "authority", "income", "tax", "department"}
    for line in ocr.lines:
        s = (line.text or "").strip()
        if not s:
            continue
        if not re.match(r"^[A-Za-z][A-Za-z .']+$", s):
            continue
        words = [w for w in s.split() if w]
        if not (1 <= len(words) <= 5):
            continue
        if any(h in s.lower() for h in headers):
            continue
        return s
    return None


def extract_address_block(ocr: OCRResult) -> Optional[str]:
    """
    Aadhaar back heuristic: capture lines after an 'Address' anchor until a PIN-like pattern.
    """
    lines = [l.text.strip() for l in ocr.lines if l.text and l.text.strip()]
    if not lines:
        return None

    start_idx = None
    for i, s in enumerate(lines):
        if "address" in s.lower():
            start_idx = i
            break
    if start_idx is None:
        return None

    collected: list[str] = []
    pin_re = re.compile(r"\b\d{6}\b")
    for s in lines[start_idx : start_idx + 10]:
        if len(collected) == 0 and "address" in s.lower():
            # strip leading 'Address:' token
            s = re.sub(r"(?i)\baddress\b\s*:?\s*", "", s).strip()
            if not s:
                continue
        collected.append(s)
        if pin_re.search(s):
            break

    addr = " ".join(collected).strip()
    return addr or None

