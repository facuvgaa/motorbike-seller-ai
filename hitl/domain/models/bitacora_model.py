from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class BitacoraMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime | None = None


class AiSummary(BaseModel):
    """Resumen ejecutivo generado por IA para que el vendedor humano decida en segundos."""

    headline: str
    bullet_points: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    recommended_action: Literal["APPROVE", "REVIEW_CAREFULLY", "REJECT"] = "REVIEW_CAREFULLY"


class BitacoraEntry(BaseModel):
    """Ficha unificada de la Bitácora Human-in-the-Loop (moto-ai + sell_ai + S3 + resumen IA)."""

    code: str
    status: str
    chat_id: str
    motorbike_id: int
    motorbike_label: str
    financing_plan_name: str | None = None
    installments: int | None = None
    list_price_ars: float | None = None
    registration_total_ars: float | None = None
    on_road_price_ars: float | None = None
    include_registration_in_financing: bool = False
    down_payment_ars: float | None = None
    total_cash_upfront_ars: float | None = None
    monthly_installment_ars: float | None = None
    net_salary_ars: float | None = None
    customer_accepted: bool = False
    stock_reserved: bool = False
    customer_name: str | None = None
    customer_dni: str | None = None
    customer_contact: str | None = None
    document_s3_url: str | None = None
    document_presigned_url: str | None = None
    observations: str | None = None
    reviewed_by: str | None = None
    human_notes: str | None = None
    created_at: datetime | None = None
    reviewed_at: datetime | None = None
    messages: list[BitacoraMessage] = Field(default_factory=list)
    ai_summary: AiSummary | None = None
