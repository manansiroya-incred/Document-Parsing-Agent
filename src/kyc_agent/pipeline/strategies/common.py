from __future__ import annotations

import re
from typing import Optional

from kyc_agent.ocr.base import OCRResult
from kyc_agent.pipeline.validators import normalize_dob_to_ddmmyyyy


def extract_dob_from_text(text: str) -> Optional[str]:
    return normalize_dob_to_ddmmyyyy(text)


_NAME_HEADERS = {
    "government", "india", "unique", "identification", "authority",
    "income", "tax", "department", "male", "female", "purus", "mahila",
    "www", "uidai", "gov", "help",
}
_GENDER_WORDS = {"male", "female", "purus", "mahila"}
_URL_PATTERN = re.compile(r"\.(gov|in|com)\b", re.IGNORECASE)


def extract_name_heuristic(ocr: OCRResult) -> Optional[str]:
    """
    Lightweight heuristic: choose a shortish alphabetic line that isn't a header, URL, or gender.
    Prefers lines with higher OCR confidence when multiple candidates exist.
    """
    candidates: list[tuple[str, float]] = []
    for line in ocr.lines:
        s = (line.text or "").strip()
        if not s:
            continue
        if not re.match(r"^[A-Za-z][A-Za-z .']+$", s):
            continue
        words = [w for w in s.split() if w]
        if not (1 <= len(words) <= 5):
            continue
        lower = s.lower()
        if any(h in lower for h in _NAME_HEADERS):
            continue
        if "www." in lower or _URL_PATTERN.search(lower):
            continue
        if len(words) == 1 and words[0].lower() in _GENDER_WORDS:
            continue
        candidates.append((s, line.confidence))
    if not candidates:
        return None
    # Prefer higher-confidence line when multiple candidates
    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates[0][0]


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

