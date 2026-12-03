import re
from datetime import datetime, timezone

from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)

# Detecta un DNI argentino escrito explícitamente por el usuario (ej: "mi dni es 38.456.789" o "DNI 38456789")
_DNI_PATTERN = re.compile(r"\bdni\b[^\d]{0,12}(\d{1,2}\.?\d{3}\.?\d{3})\b", re.IGNORECASE)


def make_enrich_vision_node(s3_bucket: str):
    async def enrich_vision_node(state: SalesWorkflowState) -> dict:
        session = state["session"]
        vision = state["vision_context"]
        user_message = state["user_message"]

        customer_name = state["customer_name"] or session.customer_name
        customer_dni = state["customer_dni"] or session.customer_dni

        # Si el cliente escribió su DNI en el texto, lo normalizamos y guardamos
        if not customer_dni and user_message:
            match = _DNI_PATTERN.search(user_message)
            if match:
                customer_dni = match.group(1).replace(".", "")

        updates: dict = {
            "customer_name": customer_name,
            "customer_dni": customer_dni,
            "updated_at": datetime.now(timezone.utc),
        }

        if vision is None:
            updated_session = session.model_copy(update=updates)
            return {
                "session": updated_session,
                "customer_name": customer_name,
                "customer_dni": customer_dni,
                "unreadable_image": False,
            }

        s3_url = (
            vision.image_id
            if vision.image_id.startswith("s3://")
            else f"s3://{s3_bucket}/{vision.image_id}"
        )
        updates["document_s3_url"] = s3_url
        updates["last_vision_summary"] = vision.resumen

        if not vision.es_legible or vision.doc_type == "NO_LEGIBLE":
            updated_session = session.model_copy(update=updates)
            return {
                "session": updated_session,
                "customer_name": customer_name,
                "customer_dni": customer_dni,
                "unreadable_image": True,
            }

        if vision.net_salary_ars is not None:
            updates["net_salary_ars"] = vision.net_salary_ars
        if vision.customer_name:
            customer_name = vision.customer_name
            updates["customer_name"] = customer_name
        if vision.customer_dni:
            customer_dni = vision.customer_dni.replace(".", "")
            updates["customer_dni"] = customer_dni

        updated_session = session.model_copy(update=updates)

        base_msg = user_message or "El cliente envió un archivo adjunto."
        enriched_msg = (
            f"{base_msg}\n\n"
            f"[Archivo analizado por vision ({vision.doc_type}): {vision.resumen}]"
        )
        return {
            "session": updated_session,
            "user_message": enriched_msg,
            "customer_name": customer_name,
            "customer_dni": customer_dni,
            "unreadable_image": False,
        }

    return enrich_vision_node
