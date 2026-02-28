from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class DocType(str, Enum):
    AADHAAR_FRONT = "AADHAAR_FRONT"
    AADHAAR_BACK = "AADHAAR_BACK"
    PAN = "PAN"
    UNKNOWN = "UNKNOWN"


class ParseStatus(str, Enum):
    OK = "OK"
    NEED_BACK_SIDE = "NEED_BACK_SIDE"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    UNSUPPORTED = "UNSUPPORTED"
    ERROR = "ERROR"


class ValidationResult(BaseModel):
    passed: bool
    rule: str
    detail: Optional[str] = None


class Evidence(BaseModel):
    page_index: int = 0
    bbox: Optional[list[int]] = None  # [x1,y1,x2,y2]
    source_hint: Optional[str] = None


class FieldValue(BaseModel):
    value: Optional[str] = None
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    source: str = "unknown"  # ocr | llm | ensemble | qr
    validation: Optional[ValidationResult] = None
    evidence: Optional[Evidence] = None


class AadhaarFields(BaseModel):
    full_name: FieldValue = Field(default_factory=FieldValue)
    dob: FieldValue = Field(default_factory=FieldValue)  # normalized DD-MM-YYYY or --/--/YYYY
    aadhaar_number: FieldValue = Field(default_factory=FieldValue)  # strict 12 digits
    address: FieldValue = Field(default_factory=FieldValue)


class PanFields(BaseModel):
    full_name: FieldValue = Field(default_factory=FieldValue)
    dob: FieldValue = Field(default_factory=FieldValue)  # normalized DD-MM-YYYY
    pan_number: FieldValue = Field(default_factory=FieldValue)  # strict regex-valid


class KYCParsedDocument(BaseModel):
    request_id: Optional[str] = None
    original_filename: Optional[str] = None

    doc_type: DocType = DocType.UNKNOWN
    status: ParseStatus = ParseStatus.OK
    rotation_applied: int = 0
    preprocess_profile: str = "raw"

    aadhaar: AadhaarFields = Field(default_factory=AadhaarFields)
    pan: PanFields = Field(default_factory=PanFields)

    duplicate: bool = False
    duplicate_reason: Optional[str] = None

    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)

    debug: dict[str, Any] = Field(default_factory=dict)

