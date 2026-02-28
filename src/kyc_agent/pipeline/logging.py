from __future__ import annotations

import json
import logging
import os
from typing import Any

from kyc_agent.pipeline.schemas import KYCParsedDocument
from kyc_agent.pipeline.storage import _masked_summary


_LOGGER_NAME = "kyc_agent"


def get_logger() -> logging.Logger:
    logger = logging.getLogger(_LOGGER_NAME)
    if logger.handlers:
        return logger

    level = os.getenv("KYC_AGENT_LOG_LEVEL", "INFO").upper()
    logger.setLevel(level)
    handler = logging.StreamHandler()
    handler.setLevel(level)
    formatter = logging.Formatter("%(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def log_event(event: str, payload: dict[str, Any]):
    logger = get_logger()
    logger.info(json.dumps({"event": event, **payload}, ensure_ascii=False))


def log_parse_result(doc: KYCParsedDocument):
    # Only masked summary goes to logs.
    log_event("parse_result", {"masked_summary": _masked_summary(doc)})

