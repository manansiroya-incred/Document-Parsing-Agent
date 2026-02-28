from __future__ import annotations

import re
from typing import Optional

from kyc_agent.ocr.base import OCRResult
from kyc_agent.pipeline.schemas import AadhaarFields, FieldValue, ValidationResult
from kyc_agent.pipeline.strategies.common import extract_address_block, extract_dob_from_text, extract_name_heuristic
from kyc_agent.pipeline.validators import is_valid_aadhaar, normalize_digits


def _best_aadhaar_candidate(text: str) -> Optional[str]:
    """
    Returns the first checksum-valid 12-digit Aadhaar candidate found in text.
    """
    digits = normalize_digits(text)
    # scan any 12-digit sequences starting 2-9
    for m in re.finditer(r"([2-9]\d{11})", digits):
        cand = m.group(1)
        if is_valid_aadhaar(cand):
            return cand
    return None


def extract_aadhaar_fields_from_ocr(ocr: OCRResult) -> AadhaarFields:
    out = AadhaarFields()

    name = extract_name_heuristic(ocr)
    if name:
        out.full_name = FieldValue(value=name, confidence=min(1.0, ocr.mean_confidence), source="ocr")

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

