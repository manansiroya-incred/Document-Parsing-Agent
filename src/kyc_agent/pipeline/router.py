from __future__ import annotations

import re

from kyc_agent.pipeline.schemas import DocType
from kyc_agent.pipeline.validators import PAN_REGEX, normalize_digits


_AADHAAR_KEYWORDS = [
    "uidai",
    "unique identification",
    "government of india",
    "year of birth",
    "dob",
]
_PAN_KEYWORDS = [
    "income tax department",
    "permanent account number",
    "govt. of india",
]


def route_from_text(text: str) -> DocType:
    t = (text or "").lower()

    aadhaar_score = sum(1 for k in _AADHAAR_KEYWORDS if k in t)
    pan_score = sum(1 for k in _PAN_KEYWORDS if k in t)

    # Aadhaar number-like
    digits = normalize_digits(text)
    has_12 = bool(re.search(r"\b[2-9]\d{11}\b", digits))

    # PAN-like
    has_pan = bool(PAN_REGEX.search(re.sub(r"[^A-Z0-9]", "", (text or "").upper())))

    if has_pan and pan_score >= aadhaar_score:
        return DocType.PAN
    if has_12 or aadhaar_score > pan_score:
        # Front vs back heuristic: presence of "address"
        if "address" in t:
            return DocType.AADHAAR_BACK
        return DocType.AADHAAR_FRONT

    return DocType.UNKNOWN

