from __future__ import annotations

import re


def mask_aadhaar(aadhaar: str) -> str:
    d = re.sub(r"\D", "", aadhaar or "")
    if len(d) != 12:
        return "INVALID_AADHAAR"
    return f"XXXXXXXX{d[-4:]}"


def mask_pan(pan: str) -> str:
    p = re.sub(r"[^A-Z0-9]", "", (pan or "").upper())
    if len(p) != 10:
        return "INVALID_PAN"
    return f"{p[:2]}XXXXXX{p[-2:]}"


def redact_free_text(text: str) -> str:
    """
    Conservative redaction to avoid leaking identifiers in logs.
    - masks 12-digit sequences (aadhaar-like)
    - masks PAN-like sequences
    """
    if not text:
        return text
    t = text
    t = re.sub(r"\b([2-9]\d{7})(\d{4})\b", r"XXXXXXXX\2", t)
    t = re.sub(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", "REDACTED_PAN", t)
    return t

