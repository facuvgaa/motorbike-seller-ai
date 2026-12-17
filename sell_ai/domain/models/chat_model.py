from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VisionContext(BaseModel):
    """Datos estructurados provenientes de `vision` (boleta de sueldo, moto o DNI)."""

    event_id: str
    image_id: str
    doc_type: str
    es_legible: bool
    confidence: float
    resumen: str
    net_salary_ars: float | None = None
    moto_marca: str | None = None
    moto_modelo: str | None = None
    customer_name: str | None = None
    customer_dni: str | None = None
    error_message: str | None = None
    raw_data: dict[str, Any] = Field(default_factory=dict)


class DealDraft(BaseModel):
    """Ficha viva de la operación en curso (working memory persistida en Redis)."""

    motorbike_id: int | None = None
    motorbike_label: str | None = None
    list_price_ars: float | None = None
    financing_type: str | None = None
    installments: int | None = None
    down_payment_ars: float | None = None
    down_payment_user_provided: bool = False
    include_registration_in_financing: bool | None = None
    monthly_installment_ars: float | None = None
    on_road_price_ars: float | None = None
    total_cash_upfront_ars: float | None = None
    eligibility: str | None = None
    customer_contact: str | None = None
    catalog_seen: dict[int, str] = Field(default_factory=dict)
    quotes_by_bike: dict[int, str] = Field(default_factory=dict)


class ConversationSession(BaseModel):
    """Estado de la conversación: vive caliente en Redis y se persiste en Postgres."""

    chat_id: str
    messages: list[ChatMessage] = Field(default_factory=list)
    customer_name: str | None = None
    customer_dni: str | None = None
    net_salary_ars: float | None = None
    document_s3_url: str | None = None
    last_vision_summary: str | None = None
    deal: DealDraft = Field(default_factory=DealDraft)
    sales_lead_code: str | None = None
    status: Literal["ACTIVE", "COMPLETED"] = "ACTIVE"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ChatReply(BaseModel):
    """Respuesta final de un turno de venta para un `chat_id`."""

    chat_id: str
    reply: str
    sales_lead_code: str | None = None
    conversation_completed: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LlmToolCall(BaseModel):
    """Representación agnóstica de una invocación de herramienta decidida por el LLM."""

    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class LlmStepResponse(BaseModel):
    """Resultado de UN paso de razonamiento del LLM (texto o tool_calls)."""

    content: str = ""
    tool_calls: list[LlmToolCall] = Field(default_factory=list)
