from dataclasses import asdict

from fastapi import APIRouter

from app.schemas.validate import (
    CheckOut,
    PreviewRequest,
    PreviewResponse,
    PreviewSummary,
    RecordResultOut,
)
from app.services.preview import Overall, SupplierRecord, preview

router = APIRouter(prefix="/validate", tags=["validate"])


@router.post("/preview", response_model=PreviewResponse)
async def validate_preview(body: PreviewRequest) -> PreviewResponse:
    """Validate supplier records without saving anything.

    Unauthenticated by design: this is the demo a controller runs on their own
    supplier list. Every record gets an ``overall`` of clean, warning, or
    blocked, plus one entry per check with its reason and evidence.
    """
    report = preview([SupplierRecord(**r.model_dump()) for r in body.records])
    return PreviewResponse(
        rule_set_version=report.rule_set_version,
        summary=PreviewSummary(
            total=len(report.results),
            clean=report.count(Overall.CLEAN),
            warning=report.count(Overall.WARNING),
            blocked=report.count(Overall.BLOCKED),
        ),
        results=[
            RecordResultOut(
                ref=r.ref,
                overall=r.overall,
                checks=[CheckOut(**asdict(c)) for c in r.checks],
            )
            for r in report.results
        ],
    )
