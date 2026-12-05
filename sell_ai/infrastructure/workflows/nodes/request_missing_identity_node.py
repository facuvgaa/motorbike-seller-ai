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

    labels: list[str] = []
    if "nombre" in missing:
        labels.append("tu **nombre completo**")
    if "dni" in missing:
        labels.append("tu **número de DNI** (o una foto del frente del DNI)")
    if "contacto" in missing:
        labels.append("tu **número de teléfono / WhatsApp** (o email de contacto)")
    if "recibo_sueldo" in missing:
        labels.append("tu **último recibo de sueldo** en PDF o foto clara (usando el clip 📎 de abajo)")

    if len(labels) == 1:
        faltante = labels[0]
    elif len(labels) == 2:
        faltante = f"{labels[0]} y {labels[1]}"
    else:
        faltante = f"{', '.join(labels[:-1])} y {labels[-1]}"

    if missing == ["recibo_sueldo"]:
        reply = (
            "¡Bárbaro, ya anoté todos tus datos! Para confirmar tu reserva con financiación propia "
            "de la agencia, solo me falta que adjuntes tu **último recibo de sueldo** (PDF o foto clara) "
            "con el clip 📎 de abajo. ¡Apenas lo subas te cierro la solicitud!"
        )
    else:
        reply = (
            f"¡Bárbaro! Antes de confirmar tu reserva y pasarla a un asesor humano, "
            f"necesito que me pases {faltante}."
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
