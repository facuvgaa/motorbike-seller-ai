from datetime import datetime, timezone

from sell_ai.domain.models.chat_model import ChatMessage
from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)


async def request_missing_identity_node(state: SalesWorkflowState) -> dict:
    """
    Guardrail #2 (determinista): frena `create_sales_lead` antes de tocar `moto-ai`
    si falta el nombre completo o el DNI del cliente.
    """
    session = state["session"]
    missing = state["missing_identity_fields"]

    if "nombre" in missing and "dni" in missing:
        faltante = "tu **nombre completo** y tu **número de DNI** (o una foto del frente del DNI)"
    elif "dni" in missing:
        faltante = "tu **número de DNI** (o una foto del frente del DNI)"
    else:
        faltante = "tu **nombre completo**"

    reply = (
        f"¡Perfecto! Antes de registrar la reserva y derivarla a un asesor humano, "
        f"necesito que me pases {faltante} para validar tu solicitud."
    )

    new_messages = [
        *session.messages,
        ChatMessage(role="user", content=state["user_message"]),
        ChatMessage(role="assistant", content=reply),
    ]
    updated = session.model_copy(
        update={
            "messages": new_messages,
            "customer_name": state["customer_name"],
            "customer_dni": state["customer_dni"],
            "updated_at": datetime.now(timezone.utc),
        }
    )
    return {
        "session": updated,
        "pending_tool_calls": [],
        "reply_text": reply,
        "sales_lead_code": session.sales_lead_code,
    }
