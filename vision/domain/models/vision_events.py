from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from vision.domain.models.docs_model import VisionAnalysisResult


class VisionRequestedEvent(BaseModel):
    """Evento de dominio emitido cuando llega una imagen para analizar."""

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    chat_id: str
    image_id: str
    mime_type: str
    user_message: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VisionCompletedEvent(BaseModel):
    """Evento de dominio emitido cuando finaliza el análisis de la imagen."""

    event_id: str
    chat_id: str
    image_id: str
    user_message: str | None = None
    status: Literal["OK", "ERROR"] = "OK"
    analysis: VisionAnalysisResult | None = None
    error_message: str | None = None
    processed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
