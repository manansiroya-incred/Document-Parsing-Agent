from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from kyc_agent.llm.gemini import GeminiClient
from kyc_agent.llm.prompts import DOC_TYPE_PROMPT, EXTRACT_AADHAAR_PROMPT, EXTRACT_PAN_PROMPT
from kyc_agent.ocr.paddle import PaddleOCRClient
from kyc_agent.pipeline.dedupe import average_hash_bgr
from kyc_agent.pipeline.dedupe_store import DedupeStore
from kyc_agent.pipeline.confidence import confidence_from_agreement, strict_id_confidence
from kyc_agent.pipeline.ingest import load_as_pages
from kyc_agent.pipeline.preprocess import iter_candidates
from kyc_agent.pipeline.router import route_from_text
from kyc_agent.pipeline.schemas import DocType, KYCParsedDocument, ParseStatus, ValidationResult
from kyc_agent.pipeline.strategies.aadhaar import extract_aadhaar_fields_from_ocr
from kyc_agent.pipeline.strategies.pan import extract_pan_fields_from_ocr
from kyc_agent.pipeline.validators import (
    is_valid_aadhaar,
    is_valid_pan,
    normalize_dob_to_ddmmyyyy,
    normalize_digits,
    normalize_name,
    normalize_pan,
)

@dataclass(frozen=True)
class _CandidateEval:
    score: float
    rotation: int
    profile: str
    image_bgr: any
    ocr: any
    doc_type_guess: DocType
    aadhaar_ok: bool
    pan_ok: bool


@dataclass(frozen=True)
class AgentConfig:
    max_candidates: int = 4
    enable_gemini: bool = True


class KYCAgent:
    def __init__(self, config: Optional[AgentConfig] = None):
        self.config = config or AgentConfig()
        self.ocr = PaddleOCRClient(lang="en")
        self.gemini = None
        if self.config.enable_gemini and os.getenv("GOOGLE_API_KEY"):
            self.gemini = GeminiClient(model="gemini-2.5-flash")

    def parse(self, input_path: str, original_filename: str | None = None, request_id: str | None = None) -> KYCParsedDocument:
        doc = KYCParsedDocument(request_id=request_id, original_filename=original_filename)

        pages = load_as_pages(input_path)
        if not pages:
            doc.status = ParseStatus.ERROR
            doc.errors.append("No pages extracted from input")
            return doc

        # For now, use first page for routing + extraction; multi-page supported in ingestion.
        page0 = pages[0].image_bgr

        # Generate preprocess candidates and OCR them, keep best scoring candidates.
        candidates = iter_candidates(page0)

        evals: list[_CandidateEval] = []
        for cand in candidates:
            ocr_res = self.ocr.extract(cand.image_bgr)
            text = ocr_res.full_text
            dt = route_from_text(text)

            aadhaar_fields = extract_aadhaar_fields_from_ocr(ocr_res)
            pan_fields = extract_pan_fields_from_ocr(ocr_res)

            aadhaar_ok = bool(aadhaar_fields.aadhaar_number.value and is_valid_aadhaar(aadhaar_fields.aadhaar_number.value))
            pan_ok = bool(pan_fields.pan_number.value and is_valid_pan(pan_fields.pan_number.value))

            score = float(ocr_res.mean_confidence)
            if aadhaar_ok:
                score += 0.50
            if pan_ok:
                score += 0.50

            # small boosts for likely doc-type hints
            if dt in {DocType.AADHAAR_FRONT, DocType.AADHAAR_BACK} and len(normalize_digits(text)) >= 12:
                score += 0.05
            if dt == DocType.PAN and len(normalize_pan(text)) >= 8:
                score += 0.05

            evals.append(
                _CandidateEval(
                    score=score,
                    rotation=cand.rotation,
                    profile=cand.profile,
                    image_bgr=cand.image_bgr,
                    ocr=ocr_res,
                    doc_type_guess=dt,
                    aadhaar_ok=aadhaar_ok,
                    pan_ok=pan_ok,
                )
            )

        evals.sort(key=lambda x: x.score, reverse=True)
        top = evals[: self.config.max_candidates]

        # Decide doc type using a combination of strict-ID evidence and router hints.
        # This prevents Aadhaar cards from being misclassified as PAN just because
        # of a spurious PAN-like pattern (e.g. noisy 'YOB:1951' text).
        aadhaar_signal = 0
        pan_signal = 0
        for e in top:
            if e.aadhaar_ok:
                aadhaar_signal += 2
            if e.doc_type_guess in {DocType.AADHAAR_FRONT, DocType.AADHAAR_BACK}:
                aadhaar_signal += 1
            if e.pan_ok:
                pan_signal += 2
            if e.doc_type_guess == DocType.PAN:
                pan_signal += 1

        doc_type: DocType = DocType.UNKNOWN
        if pan_signal > aadhaar_signal and pan_signal > 0:
            doc_type = DocType.PAN
        elif aadhaar_signal > pan_signal and aadhaar_signal > 0:
            # Prefer Aadhaar FRONT/BACK if router saw it, otherwise default to FRONT
            best_a = next(
                (e for e in top if e.doc_type_guess in {DocType.AADHAAR_FRONT, DocType.AADHAAR_BACK}),
                None,
            )
            if best_a is not None:
                doc_type = best_a.doc_type_guess
            else:
                doc_type = DocType.AADHAAR_FRONT
        else:
            # Fallback: use the router guess of the best-scoring candidate
            doc_type = top[0].doc_type_guess

        if doc_type == DocType.UNKNOWN and self.gemini:
            try:
                label = self.gemini.classify_doc_type(input_path, DOC_TYPE_PROMPT)
                if label in {d.value for d in DocType}:
                    doc_type = DocType(label)
            except Exception as e:
                doc.warnings.append(f"Gemini classifier failed: {e}")

        doc.doc_type = doc_type

        # Second-pass retry loop (bounded): pick best candidate that satisfies strict fields when possible.
        # When multiple candidates are valid, prefer ones whose router guess matches the
        # chosen doc_type and then the smallest absolute rotation (to keep images upright).
        chosen = top[0]
        if doc_type == DocType.PAN:
            valid = [e for e in top if e.pan_ok]
            if valid:
                valid.sort(
                    key=lambda e: (
                        0 if e.doc_type_guess == DocType.PAN else 1,
                        abs(e.rotation),
                        -e.score,
                    )
                )
                chosen = valid[0]
        elif doc_type in {DocType.AADHAAR_FRONT, DocType.AADHAAR_BACK}:
            valid = [e for e in top if e.aadhaar_ok]
            if valid:
                valid.sort(
                    key=lambda e: (
                        0
                        if e.doc_type_guess in {DocType.AADHAAR_FRONT, DocType.AADHAAR_BACK}
                        else 1,
                        abs(e.rotation),
                        -e.score,
                    )
                )
                chosen = valid[0]

        doc.rotation_applied = chosen.rotation
        doc.preprocess_profile = chosen.profile

        if doc_type in {DocType.AADHAAR_FRONT, DocType.AADHAAR_BACK}:
            doc.aadhaar = extract_aadhaar_fields_from_ocr(chosen.ocr)

            # Calibrate confidences using agreement across candidates
            aadhaar_vals = [extract_aadhaar_fields_from_ocr(e.ocr).aadhaar_number.value for e in top]
            aadhaar_vals = [v for v in aadhaar_vals if v and is_valid_aadhaar(v)]
            agree_id = sum(1 for v in aadhaar_vals if v == doc.aadhaar.aadhaar_number.value)
            total_id = max(1, len(aadhaar_vals))

            if doc.aadhaar.aadhaar_number.value:
                doc.aadhaar.aadhaar_number.confidence = strict_id_confidence(
                    valid=is_valid_aadhaar(doc.aadhaar.aadhaar_number.value),
                    ocr_mean_conf=chosen.ocr.mean_confidence,
                    agree=agree_id,
                    total=total_id,
                )

            if doc.aadhaar.dob.value:
                doc.aadhaar.dob.validation = ValidationResult(passed=True, rule="dob_parse")
                dob_norms = [normalize_dob_to_ddmmyyyy(extract_aadhaar_fields_from_ocr(e.ocr).dob.value or "") for e in top]
                dob_norms = [v for v in dob_norms if v]
                agree_dob = sum(1 for v in dob_norms if v == doc.aadhaar.dob.value)
                doc.aadhaar.dob.confidence = confidence_from_agreement(
                    base=chosen.ocr.mean_confidence,
                    agree=agree_dob,
                    total=max(1, len(dob_norms)),
                )
            elif doc.aadhaar.dob.value is None:
                doc.aadhaar.dob.validation = ValidationResult(passed=False, rule="dob_parse")

            if doc.aadhaar.full_name.value:
                name_norms = [normalize_name(extract_aadhaar_fields_from_ocr(e.ocr).full_name.value or "") for e in top]
                name_norms = [v for v in name_norms if v]
                agree_name = sum(1 for v in name_norms if v == normalize_name(doc.aadhaar.full_name.value or ""))
                doc.aadhaar.full_name.confidence = confidence_from_agreement(
                    base=chosen.ocr.mean_confidence,
                    agree=agree_name,
                    total=max(1, len(name_norms)),
                )
                # If the normalized name is too short or only a single token,
                # treat it as low confidence even if OCR was numerically confident.
                norm_name = normalize_name(doc.aadhaar.full_name.value)
                tokens = [t for t in norm_name.split(" ") if t]
                if len(norm_name) < 4 or len(tokens) < 2:
                    doc.aadhaar.full_name.confidence = min(doc.aadhaar.full_name.confidence, 0.4)

            if doc.aadhaar.address.value:
                addr_vals = [extract_aadhaar_fields_from_ocr(e.ocr).address.value for e in top]
                addr_vals = [v for v in addr_vals if v]
                agree_addr = sum(1 for v in addr_vals if v == doc.aadhaar.address.value)
                doc.aadhaar.address.confidence = confidence_from_agreement(
                    base=max(0.5, chosen.ocr.mean_confidence),
                    agree=agree_addr,
                    total=max(1, len(addr_vals)),
                )

            # Optional Gemini structuring for address/name/dob only (strict ID validated deterministically)
            if self.gemini and (not doc.aadhaar.address.value or doc.aadhaar.full_name.confidence < 0.8):
                try:
                    g = self.gemini.extract_json(input_path, EXTRACT_AADHAAR_PROMPT)
                    if g.parsed_json:
                        if not doc.aadhaar.full_name.value and g.parsed_json.get("full_name"):
                            doc.aadhaar.full_name.value = str(g.parsed_json.get("full_name")).strip()
                            doc.aadhaar.full_name.source = "llm"
                        if not doc.aadhaar.dob.value and g.parsed_json.get("dob"):
                            norm = normalize_dob_to_ddmmyyyy(str(g.parsed_json.get("dob")))
                            if norm:
                                doc.aadhaar.dob.value = norm
                                doc.aadhaar.dob.source = "llm"
                        if not doc.aadhaar.address.value and g.parsed_json.get("address"):
                            doc.aadhaar.address.value = str(g.parsed_json.get("address")).strip()
                            doc.aadhaar.address.source = "llm"

                        # Aadhaar number must be strict-valid to accept
                        if not doc.aadhaar.aadhaar_number.value and g.parsed_json.get("aadhaar_number"):
                            cand = normalize_digits(str(g.parsed_json.get("aadhaar_number")))
                            if is_valid_aadhaar(cand):
                                doc.aadhaar.aadhaar_number.value = cand
                                doc.aadhaar.aadhaar_number.source = "llm"
                except Exception as e:
                    doc.warnings.append(f"Gemini extraction failed: {e}")

            # Final strict validation gate for Aadhaar number
            if doc.aadhaar.aadhaar_number.value and not is_valid_aadhaar(doc.aadhaar.aadhaar_number.value):
                doc.aadhaar.aadhaar_number.value = None
                doc.status = ParseStatus.LOW_CONFIDENCE
                doc.errors.append("Aadhaar number failed Verhoeff validation")

        elif doc_type == DocType.PAN:
            doc.pan = extract_pan_fields_from_ocr(chosen.ocr)

            pan_vals = [extract_pan_fields_from_ocr(e.ocr).pan_number.value for e in top]
            pan_vals = [v for v in pan_vals if v and is_valid_pan(v)]
            agree_pan = sum(1 for v in pan_vals if v == doc.pan.pan_number.value)
            total_pan = max(1, len(pan_vals))

            if doc.pan.pan_number.value:
                doc.pan.pan_number.confidence = strict_id_confidence(
                    valid=is_valid_pan(doc.pan.pan_number.value),
                    ocr_mean_conf=chosen.ocr.mean_confidence,
                    agree=agree_pan,
                    total=total_pan,
                )

            if doc.pan.dob.value:
                doc.pan.dob.validation = ValidationResult(passed=True, rule="dob_parse")
                dob_norms = [normalize_dob_to_ddmmyyyy(extract_pan_fields_from_ocr(e.ocr).dob.value or "") for e in top]
                dob_norms = [v for v in dob_norms if v]
                agree_dob = sum(1 for v in dob_norms if v == doc.pan.dob.value)
                doc.pan.dob.confidence = confidence_from_agreement(
                    base=chosen.ocr.mean_confidence,
                    agree=agree_dob,
                    total=max(1, len(dob_norms)),
                )
            else:
                doc.pan.dob.validation = ValidationResult(passed=False, rule="dob_parse")

            if doc.pan.full_name.value:
                name_norms = [normalize_name(extract_pan_fields_from_ocr(e.ocr).full_name.value or "") for e in top]
                name_norms = [v for v in name_norms if v]
                agree_name = sum(1 for v in name_norms if v == normalize_name(doc.pan.full_name.value or ""))
                doc.pan.full_name.confidence = confidence_from_agreement(
                    base=chosen.ocr.mean_confidence,
                    agree=agree_name,
                    total=max(1, len(name_norms)),
                )
                norm_name = normalize_name(doc.pan.full_name.value)
                tokens = [t for t in norm_name.split(" ") if t]
                if len(norm_name) < 4 or len(tokens) < 2:
                    doc.pan.full_name.confidence = min(doc.pan.full_name.confidence, 0.4)

            if self.gemini and (not doc.pan.full_name.value or doc.pan.dob.confidence < 0.6):
                try:
                    g = self.gemini.extract_json(input_path, EXTRACT_PAN_PROMPT)
                    if g.parsed_json:
                        if not doc.pan.full_name.value and g.parsed_json.get("full_name"):
                            doc.pan.full_name.value = str(g.parsed_json.get("full_name")).strip()
                            doc.pan.full_name.source = "llm"
                        if not doc.pan.dob.value and g.parsed_json.get("dob"):
                            norm = normalize_dob_to_ddmmyyyy(str(g.parsed_json.get("dob")))
                            if norm:
                                doc.pan.dob.value = norm
                                doc.pan.dob.source = "llm"

                        if not doc.pan.pan_number.value and g.parsed_json.get("pan_number"):
                            cand = normalize_pan(str(g.parsed_json.get("pan_number")))
                            if is_valid_pan(cand):
                                doc.pan.pan_number.value = cand
                                doc.pan.pan_number.source = "llm"
                                doc.pan.pan_number.confidence = 0.99
                except Exception as e:
                    doc.warnings.append(f"Gemini extraction failed: {e}")

            if doc.pan.pan_number.value and not is_valid_pan(doc.pan.pan_number.value):
                doc.pan.pan_number.value = None
                doc.status = ParseStatus.LOW_CONFIDENCE
                doc.errors.append("PAN failed regex validation")
        else:
            doc.status = ParseStatus.UNSUPPORTED
            doc.errors.append("Could not determine supported document type")

        # Duplicate detection (best-effort; never fail parsing)
        try:
            img_hash = average_hash_bgr(chosen.image_bgr)
            id_tag = doc.aadhaar.aadhaar_number.value or doc.pan.pan_number.value
            from pathlib import Path

            store = DedupeStore(index_path=Path("data") / "results" / "dedupe_index.json")
            hit = store.check_and_add(img_hash, id_tag)
            doc.duplicate = hit.is_duplicate
            doc.duplicate_reason = hit.reason
        except Exception:
            pass

        # Small audit trail (PII-safe): candidate scores without OCR text.
        doc.debug["candidate_scores"] = [
            {
                "rotation": e.rotation,
                "profile": e.profile,
                "score": round(e.score, 4),
                "doc_type_guess": e.doc_type_guess,
                "aadhaar_ok": e.aadhaar_ok,
                "pan_ok": e.pan_ok,
            }
            for e in top
        ]

        return doc

