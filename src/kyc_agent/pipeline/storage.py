from __future__ import annotations

import json
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from kyc_agent import __version__
from kyc_agent.pipeline.schemas import KYCParsedDocument
from kyc_agent.pipeline.validators import normalize_digits, normalize_pan
from kyc_agent.pipeline.pii import mask_aadhaar, mask_pan


@dataclass(frozen=True)
class StorageConfig:
    results_dir: Path


def _masked_summary(doc: KYCParsedDocument) -> dict[str, Any]:
    aadhaar = doc.aadhaar.aadhaar_number.value
    pan = doc.pan.pan_number.value
    return {
        "request_id": doc.request_id,
        "doc_type": doc.doc_type,
        "status": doc.status,
        "aadhaar_masked": mask_aadhaar(aadhaar) if aadhaar else None,
        "pan_masked": mask_pan(pan) if pan else None,
        "rotation_applied": doc.rotation_applied,
        "preprocess_profile": doc.preprocess_profile,
    }


class ResultStore:
    def __init__(self, config: StorageConfig):
        self.config = config
        self.config.results_dir.mkdir(parents=True, exist_ok=True)

    def write_jsonl(self, doc: KYCParsedDocument, filename: str = "parsed_results.jsonl") -> Path:
        path = self.config.results_dir / filename
        record = {
            "pipeline_version": __version__,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "masked_summary": _masked_summary(doc),
            "full_result": doc.model_dump(),
        }
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return path

