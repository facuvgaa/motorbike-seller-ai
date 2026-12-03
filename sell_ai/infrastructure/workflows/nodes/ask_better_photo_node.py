from datetime import datetime, timezone

from sell_ai.domain.models.chat_model import ChatMessage
from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)


async def ask_better_photo_node(state: SalesWorkflowState) -> dict:
    """Guardrail #1: si vision marcó NO_LEGIBLE, responde sin gastar tokens en Bedrock."""
    session = state["session"]
    reply = (
        "Recibí tu archivo, pero la imagen salió poco legible y no pude leer los datos "
        "con claridad. ¿Me la podrías reenviar más nítida o en PDF original?"
    )
    new_messages = [
        *session.messages,
        ChatMessage(role="user", content=state["user_message"] or "[Archivo adjunto]"),
        ChatMessage(role="assistant", content=reply),
    ]
    updated = session.model_copy(
        update={
            "messages": new_messages,
            "updated_at": datetime.now(timezone.utc),
        }
    )
    return {
        "session": updated,
        "reply_text": reply,
        "sales_lead_code": session.sales_lead_code,
    }
