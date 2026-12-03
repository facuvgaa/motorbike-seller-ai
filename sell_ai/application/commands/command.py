from pydantic import BaseModel, ConfigDict, Field

from sell_ai.domain.models.chat_model import VisionContext


class HandleSalesTurnCommand(BaseModel):
    """Command para procesar un turno de venta (desde HTTP o desde Kafka `vision.results`)."""

    model_config = ConfigDict(frozen=True)

    chat_id: str = Field(min_length=1)
    user_message: str | None = None
    vision_context: VisionContext | None = None
    notify_async: bool = False


class CloseConversationCommand(BaseModel):
    """Command para cerrar una charla activa: persiste de Redis a Postgres y limpia Redis."""

    model_config = ConfigDict(frozen=True)

    chat_id: str = Field(min_length=1)
