from typing import Any, TypedDict

from sell_ai.domain.models.chat_model import (
    ConversationSession,
    LlmToolCall,
    VisionContext,
)


class SalesWorkflowState(TypedDict):
    session: ConversationSession
    user_message: str
    vision_context: VisionContext | None

    # Identidad del cliente (obligatoria por guardrail antes de crear SalesLead)
    customer_name: str | None
    customer_dni: str | None
    missing_identity_fields: list[str]

    # Control de flujo ReAct + guardrails
    unreadable_image: bool
    llm_messages: list[dict[str, Any]]
    pending_tool_calls: list[LlmToolCall]
    tool_round: int
    max_tool_rounds: int

    # Salida del turno
    reply_text: str
    sales_lead_code: str | None
