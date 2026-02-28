from __future__ import annotations

import re
from typing import Optional

from kyc_agent.ocr.base import OCRResult
from kyc_agent.pipeline.schemas import FieldValue, PanFields, ValidationResult
from kyc_agent.pipeline.strategies.common import extract_dob_from_text, extract_name_heuristic
from kyc_agent.pipeline.validators import is_valid_pan, normalize_pan


def _best_pan_candidate(text: str) -> Optional[str]:
    t = normalize_pan(text)
    # look for PAN-like 10-char sequences
    for m in re.finditer(r"([A-Z]{5}[0-9]{4}[A-Z])", t):
        cand = m.group(1)
        if is_valid_pan(cand):
            return cand
    return None


def extract_pan_fields_from_ocr(ocr: OCRResult) -> PanFields:
    out = PanFields()

    name = extract_name_heuristic(ocr)
    if name:
        out.full_name = FieldValue(value=name, confidence=min(1.0, ocr.mean_confidence), source="ocr")

    dob = extract_dob_from_text(ocr.full_text)
    if dob:
        out.dob = FieldValue(value=dob, confidence=min(1.0, ocr.mean_confidence), source="ocr")

    pan = _best_pan_candidate(ocr.full_text)
    if pan:
        out.pan_number = FieldValue(
            value=pan,
            confidence=min(1.0, max(0.7, ocr.mean_confidence)),
            source="ocr",
            validation=ValidationResult(passed=True, rule="pan_regex"),
        )
    else:
        out.pan_number = FieldValue(
            value=None,
            confidence=min(0.6, ocr.mean_confidence),
            source="ocr",
            validation=ValidationResult(passed=False, rule="pan_regex", detail="No regex-valid PAN candidate found"),
        )

    return out

