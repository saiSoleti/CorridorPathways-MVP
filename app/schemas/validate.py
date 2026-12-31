from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.preview import Overall
from app.validators import Severity

MAX_PREVIEW_RECORDS = 500


class PreviewRecordIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=200)

    ref: str = Field(min_length=1, description="Caller's row reference, echoed back")
    legal_name: str | None = None
    clabe: str | None = None
    rfc: str | None = None


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    country: Literal["MX"] = "MX"
    records: list[PreviewRecordIn] = Field(min_length=1, max_length=MAX_PREVIEW_RECORDS)


class CheckOut(BaseModel):
    code: str
    passed: bool
    severity: Severity
    message: str
    evidence: dict[str, Any]


class RecordResultOut(BaseModel):
    ref: str
    overall: Overall
    checks: list[CheckOut]


class PreviewSummary(BaseModel):
    total: int
    clean: int
    warning: int
    blocked: int


class PreviewResponse(BaseModel):
    rule_set_version: str
    summary: PreviewSummary
    results: list[RecordResultOut]
