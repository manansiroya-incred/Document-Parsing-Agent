from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from kyc_agent.llm.gemini import GeminiClient
from kyc_agent.llm.prompts import DOC_TYPE_PROMPT, EXTRACT_AADHAAR_PROMPT, EXTRACT_PAN_PROMPT
from kyc_agent.pipeline.dedupe import average_hash_bgr
from kyc_agent.pipeline.dedupe_store import DedupeStore
from kyc_agent.pipeline.ingest import load_as_pages
from kyc_agent.pipeline.schemas import (
    AadhaarFields,
    DocType,
    FieldValue,
    KYCParsedDocument,
    PanFields,
    ParseStatus,
    ValidationResult,
)
from kyc_agent.pipeline.validators import (
    is_valid_aadhaar,
    is_valid_pan,
    normalize_dob_to_ddmmyyyy,
    normalize_digits,
    normalize_pan,
)


def _make_field(value: str | None, confidence: float, source: str = "llm") -> FieldValue:
    fv = FieldValue()
    if value is None:
        return fv
    v = str(value).strip()
    if not v:
        return fv
    fv.value = v
    fv.confidence = max(0.0, min(1.0, confidence))
    fv.source = source
    return fv


@dataclass(frozen=True)
class AgentConfig:
    enable_gemini: bool = True


class KYCAgent:
    """
    Gemini-only KYC parsing agent.

    - Uses Gemini for doc-type classification and field extraction.
    - Uses deterministic validators (Verhoeff / PAN regex) for IDs.
    - No OCR-based text extraction or heuristics.
    """

    def __init__(self, config: Optional[AgentConfig] = None):
        self.config = config or AgentConfig()
        self.gemini: Optional[GeminiClient] = None
        if self.config.enable_gemini and os.getenv("GOOGLE_API_KEY"):
            self.gemini = GeminiClient(model="gemini-2.5-flash")

    def _classify_doc_type(self, input_path: str, doc: KYCParsedDocument) -> DocType:
        dt: DocType = DocType.UNKNOWN
        if not self.gemini:
            doc.status = ParseStatus.ERROR
            doc.errors.append("Gemini is not configured (missing GOOGLE_API_KEY).")
            return dt
        try:
            label = self.gemini.classify_doc_type(input_path, DOC_TYPE_PROMPT)
            if label in {d.value for d in DocType}:
                dt = DocType(label)
            else:
                doc.warnings.append(f"Gemini returned unknown doc_type label: {label!r}")
        except Exception as e:
            doc.status = ParseStatus.ERROR
            doc.errors.append(f"Gemini doc-type classification failed: {e}")
        return dt

    def _populate_aadhaar_from_llm(self, doc: KYCParsedDocument, data: dict, is_back: bool) -> None:
        # Aadhaar number (strictly validated)
        aad_raw = data.get("aadhaar_number")
        if aad_raw is not None:
            cand = normalize_digits(str(aad_raw))
            fv = FieldValue()
            if is_valid_aadhaar(cand):
                fv.value = cand
                fv.confidence = 0.98
                fv.source = "llm"
                fv.validation = ValidationResult(passed=True, rule="verhoeff")
            else:
                fv.value = None
                fv.confidence = 0.2
                fv.source = "llm"
                fv.validation = ValidationResult(
                    passed=False,
                    rule="verhoeff",
                    detail="LLM Aadhaar candidate failed checksum",
                )
            doc.aadhaar.aadhaar_number = fv

        # Address is expected primarily on the back side
        addr_raw = data.get("address")
        if addr_raw is not None and is_back:
            doc.aadhaar.address = _make_field(addr_raw, 0.85, source="llm")

        # Name and DOB only make sense on the FRONT side
        if not is_back:
            name_raw = data.get("full_name")
            if name_raw is not None:
                doc.aadhaar.full_name = _make_field(name_raw, 0.9, source="llm")

            dob_raw = data.get("dob")
            if dob_raw is not None:
                raw_str = str(dob_raw).strip()
                norm = normalize_dob_to_ddmmyyyy(raw_str)
                val = norm or raw_str
                fv = _make_field(val, 0.9, source="llm")
                fv.validation = ValidationResult(passed=bool(norm), rule="dob_parse")
                doc.aadhaar.dob = fv

    def _populate_pan_from_llm(self, doc: KYCParsedDocument, data: dict) -> None:
        name_raw = data.get("full_name")
        if name_raw is not None:
            doc.pan.full_name = _make_field(name_raw, 0.9, source="llm")

        dob_raw = data.get("dob")
        if dob_raw is not None:
            raw_str = str(dob_raw).strip()
            norm = normalize_dob_to_ddmmyyyy(raw_str)
            val = norm or raw_str
            fv = _make_field(val, 0.9, source="llm")
            fv.validation = ValidationResult(passed=bool(norm), rule="dob_parse")
            doc.pan.dob = fv

        pan_raw = data.get("pan_number")
        if pan_raw is not None:
            cand = normalize_pan(str(pan_raw))
            fv = FieldValue()
            if is_valid_pan(cand):
                fv.value = cand
                fv.confidence = 0.98
                fv.source = "llm"
                fv.validation = ValidationResult(passed=True, rule="pan_regex")
            else:
                fv.value = None
                fv.confidence = 0.2
                fv.source = "llm"
                fv.validation = ValidationResult(
                    passed=False,
                    rule="pan_regex",
                    detail="LLM PAN candidate failed regex",
                )
            doc.pan.pan_number = fv

    def parse(
        self,
        input_path: str,
        original_filename: str | None = None,
        request_id: str | None = None,
    ) -> KYCParsedDocument:
        doc = KYCParsedDocument(request_id=request_id, original_filename=original_filename)

        pages = load_as_pages(input_path)
        if not pages:
            doc.status = ParseStatus.ERROR
            doc.errors.append("No pages extracted from input")
            return doc

        # For now we assume images are upright enough for Gemini; no OCR/preprocess search.
        doc.rotation_applied = 0
        doc.preprocess_profile = "raw"

        # 1) Doc-type classification via Gemini
        doc_type = self._classify_doc_type(input_path, doc)
        doc.doc_type = doc_type
        if doc.status == ParseStatus.ERROR:
            return doc

        # 2) Field extraction via Gemini JSON
        if self.gemini and doc_type in {DocType.AADHAAR_FRONT, DocType.AADHAAR_BACK}:
            try:
                g = self.gemini.extract_json(input_path, EXTRACT_AADHAAR_PROMPT)
                doc.debug["llm_text"] = g.text
                if g.parsed_json:
                    self._populate_aadhaar_from_llm(doc, g.parsed_json, is_back=(doc_type == DocType.AADHAAR_BACK))
            except Exception as e:
                doc.status = ParseStatus.ERROR
                doc.errors.append(f"Gemini Aadhaar extraction failed: {e}")
        elif self.gemini and doc_type == DocType.PAN:
            try:
                g = self.gemini.extract_json(input_path, EXTRACT_PAN_PROMPT)
                doc.debug["llm_text"] = g.text
                if g.parsed_json:
                    self._populate_pan_from_llm(doc, g.parsed_json)
            except Exception as e:
                doc.status = ParseStatus.ERROR
                doc.errors.append(f"Gemini PAN extraction failed: {e}")
        else:
            # Unsupported or unknown type
            doc.status = ParseStatus.UNSUPPORTED
            doc.errors.append("Unsupported or unknown document type")

        # 3) Duplicate detection (best-effort; never fail parsing)
        try:
            img_hash = average_hash_bgr(pages[0].image_bgr)
            id_tag = doc.aadhaar.aadhaar_number.value or doc.pan.pan_number.value
            store = DedupeStore(index_path=Path("data") / "results" / "dedupe_index.json")
            hit = store.check_and_add(img_hash, id_tag)
            doc.duplicate = hit.is_duplicate
            doc.duplicate_reason = hit.reason
        except Exception:
            pass

        # Omit irrelevant doc block for downstream consumers
        if doc.doc_type in {DocType.AADHAAR_FRONT, DocType.AADHAAR_BACK}:
            doc.pan = PanFields()
        elif doc.doc_type == DocType.PAN:
            doc.aadhaar = AadhaarFields()

        return doc

    def parse_multi(
        self,
        input_paths: list[str],
        original_filenames: list[str] | None = None,
        request_id: str | None = None,
    ) -> KYCParsedDocument:
        """
        Parse 1 or 2 images. When 2 images are Aadhaar front + back, merge into one result.
        """
        if not input_paths:
            doc = KYCParsedDocument(request_id=request_id, original_filename=None)
            doc.status = ParseStatus.ERROR
            doc.errors.append("No files provided")
            return doc

        names = original_filenames or [Path(p).name for p in input_paths]
        results: list[KYCParsedDocument] = []
        for path, name in zip(input_paths, names):
            results.append(self.parse(path, original_filename=name, request_id=request_id))

        if len(results) == 1:
            return results[0]

        # 2 images: merge if one is AADHAAR_FRONT and one is AADHAAR_BACK
        a, b = results[0], results[1]
        front = a if a.doc_type == DocType.AADHAAR_FRONT else (b if b.doc_type == DocType.AADHAAR_FRONT else None)
        back = a if a.doc_type == DocType.AADHAAR_BACK else (b if b.doc_type == DocType.AADHAAR_BACK else None)

        if front is not None and back is not None:
            merged = front.model_copy(deep=True)
            merged.original_filename = ", ".join(names)
            if back.aadhaar.address.value:
                merged.aadhaar.address = back.aadhaar.address
            if not merged.aadhaar.aadhaar_number.value and back.aadhaar.aadhaar_number.value:
                merged.aadhaar.aadhaar_number = back.aadhaar.aadhaar_number
            merged.pan = PanFields()
            return merged

        return results[0]

