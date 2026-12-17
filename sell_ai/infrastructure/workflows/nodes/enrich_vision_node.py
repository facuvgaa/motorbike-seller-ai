import re
from datetime import datetime, timezone

from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)

# Detecta un DNI argentino escrito explícitamente por el usuario (ej: "mi dni es 38.456.789" o "DNI 38456789")
_DNI_PATTERN = re.compile(r"\bdni\b[^\d]{0,12}(\d{1,2}\.?\d{3}\.?\d{3})\b", re.IGNORECASE)
_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_CONTEXT_PATTERN = re.compile(
    r"(?:tel[eé]fono|cel(?:ular)?|whatsapp|wsp|contacto|n[uú]mero)[^\d+]{0,15}(\+?\d[\d\s\-]{7,15}\d)",
    re.IGNORECASE,
)
_AGENCY_FINANCING_PATTERN = re.compile(
    r"(?:\bno\s+tengo\s+tarjeta\b|\bsin\s+tarjeta\b|\bfinanciaci[oó]n\s+(?:propia|de\s+la\s+agencia)\b|\bcon\s+recibo\s+de\s+sueldo\b)",
    re.IGNORECASE,
)
_CREDIT_CARD_PATTERN = re.compile(
    r"(?:\bcon\s+tarjeta\b|\btarjeta\s+de\s+cr[eé]dito\b|\bpago\s+con\s+tarjeta\b|\buso\s+(?:la\s+)?tarjeta\b|\bcon\s+cr[eé]dito\b)",
    re.IGNORECASE,
)


def _extract_financing_type(text: str | None) -> str | None:
    if not text:
        return None
    # Evaluar primero "no tengo tarjeta" / "financiación propia" para no confundir con "tarjeta"
    if _AGENCY_FINANCING_PATTERN.search(text):
        return "AGENCY_FINANCING"
    if _CREDIT_CARD_PATTERN.search(text):
        return "CREDIT_CARD"
    return None


def _extract_contact(text: str | None) -> str | None:
    if not text:
        return None
    m_email = _EMAIL_PATTERN.search(text)
    if m_email:
        return m_email.group(0).strip()
    m_phone = _PHONE_CONTEXT_PATTERN.search(text)
    if m_phone:
        digits = re.sub(r"\D", "", m_phone.group(1))
        if 8 <= len(digits) <= 15:
            return m_phone.group(1).strip()
    return None


def make_enrich_vision_node(s3_bucket: str):
    async def enrich_vision_node(state: SalesWorkflowState) -> dict:
        session = state["session"]
        vision = state["vision_context"]
        user_message = state["user_message"]

        customer_name = state["customer_name"] or session.customer_name
        customer_dni = state["customer_dni"] or session.customer_dni

        # Si el cliente escribió su DNI o contacto en el texto, lo normalizamos y guardamos
        if not customer_dni and user_message:
            match = _DNI_PATTERN.search(user_message)
            if match:
                customer_dni = match.group(1).replace(".", "")

        deal = session.deal
        deal_updates: dict = {}
        if not deal.customer_contact and user_message:
            found_contact = _extract_contact(user_message)
            if found_contact:
                deal_updates["customer_contact"] = found_contact
        if user_message:
            inferred_financing = _extract_financing_type(user_message)
            if inferred_financing and inferred_financing != deal.financing_type:
                deal_updates["financing_type"] = inferred_financing
        if deal_updates:
            deal = deal.model_copy(update=deal_updates)

        updates: dict = {
            "customer_name": customer_name,
            "customer_dni": customer_dni,
            "deal": deal,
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
