from pydantic import BaseModel, ConfigDict, Field

from vision.domain.models.vision_events import VisionRequestedEvent


class IngestImageCommand(BaseModel):
    """Command de entrada para subir una imagen y disparar su análisis."""

    model_config = ConfigDict(frozen=True)

    chat_id: str = Field(min_length=1)
    image_bytes: bytes = Field(min_length=1)
    mime_type: str = Field(min_length=1)
    user_message: str | None = None


class AnalyzeImageCommand(BaseModel):
    """Command de entrada para descargar y analizar una imagen ya almacenada."""

    model_config = ConfigDict(frozen=True)

    event_id: str = Field(min_length=1)
    chat_id: str = Field(min_length=1)
    image_id: str = Field(min_length=1)
    mime_type: str = Field(min_length=1)
    user_message: str | None = None

    @classmethod
    def from_event(cls, event: VisionRequestedEvent) -> "AnalyzeImageCommand":
        return cls(
            event_id=event.event_id,
            chat_id=event.chat_id,
            image_id=event.image_id,
            mime_type=event.mime_type,
            user_message=event.user_message,
        )
