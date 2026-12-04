from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ReviewBitacoraEntryCommand(BaseModel):
    """Command para registrar la decisión humana (APPROVE / REJECT) en una ficha de bitácora."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(min_length=1)
    decision: Literal["APPROVE", "REJECT"]
    reviewed_by: str = Field(min_length=1)
    human_notes: str | None = None
