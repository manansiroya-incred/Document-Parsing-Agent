from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Optional

from kyc_agent.pipeline.validators import (
    is_valid_aadhaar,
    normalize_digits,
    normalize_dob_to_ddmmyyyy,
    normalize_name,
)


@dataclass(frozen=True)
class FieldScore:
    field: str
    passed: bool
    reason: str | None = None


def semantic_dob_match(pred: str | None, gt: str | None) -> FieldScore:
    p = normalize_dob_to_ddmmyyyy(pred or "")
    g = normalize_dob_to_ddmmyyyy(gt or "")
    if not g:
        return FieldScore(field="dob", passed=False, reason="gt_missing_or_unparseable")
    if not p:
        return FieldScore(field="dob", passed=False, reason="pred_missing_or_unparseable")
    return FieldScore(field="dob", passed=(p == g), reason=None if p == g else f"mismatch pred={p} gt={g}")


def strict_aadhaar_match(pred: str | None, gt: str | None) -> FieldScore:
    g = normalize_digits(gt or "")
    if len(g) != 12 or not is_valid_aadhaar(g):
        return FieldScore(field="aadhaar_number", passed=False, reason="invalid_gt")
    p = normalize_digits(pred or "")
    if len(p) != 12:
        return FieldScore(field="aadhaar_number", passed=False, reason="pred_not_12_digits")
    if not is_valid_aadhaar(p):
        return FieldScore(field="aadhaar_number", passed=False, reason="pred_verhoeff_fail")
    return FieldScore(field="aadhaar_number", passed=(p == g), reason=None if p == g else "strict_mismatch")


def normalized_name_match(pred: str | None, gt: str | None) -> FieldScore:
    p = normalize_name(pred or "")
    g = normalize_name(gt or "")
    if not g:
        return FieldScore(field="full_name", passed=False, reason="gt_missing")
    if not p:
        return FieldScore(field="full_name", passed=False, reason="pred_missing")
    return FieldScore(field="full_name", passed=(p == g), reason=None if p == g else "normalized_mismatch")


def load_ground_truth(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

