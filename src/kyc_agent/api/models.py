from __future__ import annotations

from pydantic import BaseModel, Field

from kyc_agent.pipeline.schemas import PublicKYCFields


class ParseResponse(BaseModel):
    request_id: str = Field(..., description="Unique request identifier")
    result: PublicKYCFields


class BenchmarkResponse(BaseModel):
    filename: str
    results: list[dict]
    evaluation: list[dict] = Field(default_factory=list)

