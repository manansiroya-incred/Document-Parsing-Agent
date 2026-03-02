from __future__ import annotations

import re
from typing import List, Optional

from kyc_agent.ocr.base import OCRResult
from kyc_agent.pipeline.schemas import AadhaarFields, DocType, FieldValue, ValidationResult
from kyc_agent.pipeline.strategies.common import extract_address_block, extract_dob_from_text, extract_name_heuristic
from kyc_agent.pipeline.validators import is_valid_aadhaar, normalize_digits

# 4-4-4 spaced pattern (e.g. "9117 8509 4102")
_AADHAAR_444_PATTERN = re.compile(r"\b([2-9]\d{3})\s+(\d{4})\s+(\d{4})\b")


def _all_aadhaar_candidates(text: str) -> List[str]:
    """Return all Verhoeff-valid 12-digit Aadhaar candidates in order of appearance."""
    digits = normalize_digits(text)
    seen: set[str] = set()
    out: List[str] = []
    for m in re.finditer(r"([2-9]\d{11})", digits):
        cand = m.group(1)
        if cand not in seen and is_valid_aadhaar(cand):
            seen.add(cand)
            out.append(cand)
    return out


def _best_aadhaar_candidate(text: str) -> Optional[str]:
    """
    Prefer Aadhaar number that appears in 4-4-4 format in text; otherwise first valid candidate.
    """
    # Prefer candidate that appears in spaced 4-4-4 form (standard card layout)
    for m in _AADHAAR_444_PATTERN.finditer(text):
        cand = m.group(1) + m.group(2) + m.group(3)
        if is_valid_aadhaar(cand):
            return cand
    # Fallback: first valid from digit scan
    all_cands = _all_aadhaar_candidates(text)
    return all_cands[0] if all_cands else None


def extract_aadhaar_fields_from_ocr(ocr: OCRResult, doc_type: DocType | None = None) -> AadhaarFields:
    out = AadhaarFields()
    is_back = doc_type == DocType.AADHAAR_BACK

    if not is_back:
        name = extract_name_heuristic(ocr)
        if name:
            out.full_name = FieldValue(value=name, confidence=min(1.0, ocr.mean_confidence), source="ocr")

    if not is_back:
        dob = extract_dob_from_text(ocr.full_text)
        if dob:
            out.dob = FieldValue(value=dob, confidence=min(1.0, ocr.mean_confidence), source="ocr")

    aadhaar = _best_aadhaar_candidate(ocr.full_text)
    if aadhaar:
        out.aadhaar_number = FieldValue(
            value=aadhaar,
            confidence=min(1.0, max(0.7, ocr.mean_confidence)),
            source="ocr",
            validation=ValidationResult(passed=True, rule="verhoeff"),
        )
    else:
        out.aadhaar_number = FieldValue(
            value=None,
            confidence=min(0.6, ocr.mean_confidence),
            source="ocr",
            validation=ValidationResult(passed=False, rule="verhoeff", detail="No valid Aadhaar candidate found"),
        )

    addr = extract_address_block(ocr)
    if addr:
        out.address = FieldValue(value=addr, confidence=min(1.0, ocr.mean_confidence), source="ocr")

    return out

