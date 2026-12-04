from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from hitl.application.commands.command import ReviewBitacoraEntryCommand
from hitl.domain.models.bitacora_model import BitacoraEntry

router = APIRouter(prefix="/hitl", tags=["hitl-bitacora"])


class ReviewRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    reviewed_by: str = Field(min_length=1)
    human_notes: str | None = None


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/entries", response_model=list[BitacoraEntry])
async def list_entries(
    request: Request,
    status_filter: str | None = None,
) -> list[BitacoraEntry]:
    return await request.app.state.list_entries_use_case.execute(status=status_filter)


@router.get("/entries/{code}", response_model=BitacoraEntry)
async def get_entry_detail(
    request: Request,
    code: str,
    include_ai_summary: bool = True,
) -> BitacoraEntry:
    entry = await request.app.state.get_detail_use_case.execute(
        code=code,
        include_ai_summary=include_ai_summary,
    )
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe ficha de bitácora con código={code}",
        )
    return entry


@router.patch("/entries/{code}/review", response_model=BitacoraEntry)
async def review_entry(
    request: Request,
    code: str,
    body: ReviewRequest,
) -> BitacoraEntry:
    try:
        return await request.app.state.review_entry_use_case.execute(
            ReviewBitacoraEntryCommand(
                code=code,
                decision=body.decision,
                reviewed_by=body.reviewed_by,
                human_notes=body.human_notes,
            )
        )
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=exc.response.text,
        ) from exc
