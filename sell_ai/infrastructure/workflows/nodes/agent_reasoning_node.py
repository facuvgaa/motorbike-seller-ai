import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from sell_ai.domain.models.chat_model import ChatMessage
from sell_ai.domain.ports.moto_catalog_port import MotoCatalogPort
from sell_ai.domain.ports.sales_llm_port import SalesLlmPort
from sell_ai.domain.prompts.sales_prompt import build_sales_system_prompt
from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)

logger = logging.getLogger(__name__)


def format_catalog_entry(bike: dict[str, Any]) -> str:
    label = f"{bike.get('brand', '')} {bike.get('model', '')} ({bike.get('year', '')})".strip()
    parts = [label]
    if bike.get("displacementCc") is not None:
        parts.append(f"{bike['displacementCc']}cc")
    if bike.get("category"):
        parts.append(str(bike["category"]))
    if bike.get("priceArs") is not None:
        parts.append(f"${float(bike['priceArs']):,.0f} ARS")
    if bike.get("stock") is not None:
        parts.append(f"stock={int(bike['stock'])}")
    return " | ".join(parts)


_PLACEHOLDER_NAMES = {
    "cliente",
    "usuario",
    "nombre",
    "nombre completo",
    "n/a",
    "na",
    "none",
    "null",
    "pendiente",
    "desconocido",
    "sin datos",
    "test",
    "ejemplo",
    "anonimo",
    "anónimo",
}

_PLACEHOLDER_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "ejemplo.com",
    "test.com",
    "placeholder.com",
    "invalid",
    "mail.invalid",
}

_PLACEHOLDER_NUMBER_SEQUENCES = {
    "1234567",
    "12345678",
    "123456789",
    "1234567890",
    "01234567",
    "012345678",
    "87654321",
    "98765432",
    "987654321",
}


def _is_valid_customer_name(value: str | None) -> bool:
    if not value:
        return False
    cleaned = " ".join(value.strip().split())
    if not cleaned or cleaned.lower() in _PLACEHOLDER_NAMES:
        return False
    if cleaned.lower().startswith(("cliente ", "usuario ", "placeholder")):
        return False
    letters = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", cleaned)
    return len(letters) >= 2


def _is_valid_dni(value: str | None) -> bool:
    if not value:
        return False
    digits = re.sub(r"\D", "", value)
    if not (7 <= len(digits) <= 8):
        return False
    if len(set(digits)) == 1 or digits in _PLACEHOLDER_NUMBER_SEQUENCES:
        return False
    return True


def _is_valid_contact(value: str | None) -> bool:
    if not value:
        return False
    cleaned = value.strip()
    if not cleaned or cleaned.lower().startswith("chat-"):
        return False
    if "@" in cleaned:
        local, _, domain = cleaned.rpartition("@")
        domain_l = domain.lower()
        if not local or "." not in domain_l:
            return False
        if domain_l in _PLACEHOLDER_EMAIL_DOMAINS:
            return False
        return True
    digits = re.sub(r"\D", "", cleaned)
    if not (8 <= len(digits) <= 15):
        return False
    if len(set(digits)) == 1 or digits in _PLACEHOLDER_NUMBER_SEQUENCES:
        return False
    return True

SALES_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_motorbikes",
            "description": (
                "Consulta el catálogo real de motos en stock de la concesionaria. "
                "Llamala SIN argumentos para ver todas las motos disponibles (110cc, 125cc, 150cc, 200cc, 250cc), "
                "o filtrá opcionalmente por marca/modelo solo si el cliente pidió uno puntual."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "brand": {"type": "string"},
                    "model": {"type": "string"},
                    "onlyInStock": {"type": "boolean"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_financing",
            "description": (
                "Calcula cuotas, patentamiento, formularios y precio puesto en calle. "
                "Usa financingType='CREDIT_CARD' para cuotas con tarjeta de crédito (3, 6, 12 o 18 cuotas, "
                "sin anticipo obligatorio ni recibo de sueldo) o financingType='AGENCY_FINANCING' para "
                "financiación propia de la agencia (6, 12, 18 o 24 cuotas, con recibo de sueldo y anticipo mínimo). "
                "El sueldo neto verificado se inyecta automáticamente desde Vision (NUNCA lo inventes)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "motorbikeId": {"type": "integer"},
                    "installments": {"type": "integer", "enum": [3, 6, 12, 18, 24]},
                    "financingType": {
                        "type": "string",
                        "enum": ["CREDIT_CARD", "AGENCY_FINANCING"],
                    },
                    "downPaymentArs": {"type": "number"},
                    "includeRegistrationInFinancing": {"type": "boolean"},
                },
                "required": ["motorbikeId", "installments", "financingType"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_sales_lead",
            "description": (
                "Crea un anuncio de venta Human-in-the-Loop para que un asesor humano cierre la operación. "
                "SOLO llamarla cuando el cliente YA informó su nombre real, DNI real y teléfono/WhatsApp o email real "
                "(NUNCA inventes placeholders como 'Cliente', '00000000' o 'cliente@example.com'). "
                "El sueldo neto y la URL S3 se inyectan automáticamente desde Vision."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "idempotencyKey": {"type": "string"},
                    "chatId": {"type": "string"},
                    "motorbikeId": {"type": "integer"},
                    "installments": {"type": "integer"},
                    "financingType": {
                        "type": "string",
                        "enum": ["CREDIT_CARD", "AGENCY_FINANCING"],
                    },
                    "downPaymentArs": {"type": "number"},
                    "includeRegistrationInFinancing": {"type": "boolean"},
                    "customerAccepted": {"type": "boolean"},
                    "customerName": {"type": "string"},
                    "customerDni": {"type": "string"},
                    "customerContact": {
                        "type": "string",
                        "description": "Teléfono, WhatsApp o email real informado por el cliente (NUNCA usar el chatId).",
                    },
                    "observations": {"type": "string"},
                },
                "required": ["idempotencyKey", "chatId", "motorbikeId", "customerAccepted"],
            },
        },
    },
]


# Ventana deslizante de historial: los datos críticos (moto, cuotas, DNI, sueldo, catálogo)
# viven en `DealDraft` + system prompt, así que 6 mensajes (3 intercambios) alcanzan y reducen tokens.
HISTORY_WINDOW_MESSAGES = 6


def make_agent_reasoning_node(
    llm: SalesLlmPort,
    catalog: MotoCatalogPort | None = None,
):
    async def agent_reasoning_node(state: SalesWorkflowState) -> dict:
        session = state["session"]
        llm_messages = list(state["llm_messages"])

        # Guardrail determinista anti-alucinación de modelos:
        # En el Turno 1 (cuando `catalog_seen` está vacío), precargamos el catálogo real en stock
        # desde `moto-ai` ANTES de invocar al LLM (evita modelos inventados y ahorra 1 roundtrip LLM).
        if not llm_messages and catalog is not None and not session.deal.catalog_seen:
            try:
                bikes = await catalog.search_motorbikes(only_in_stock=True)
                if isinstance(bikes, list):
                    seen: dict[int, str] = {}
                    for bike in bikes:
                        if isinstance(bike, dict) and bike.get("id") is not None:
                            seen[int(bike["id"])] = format_catalog_entry(bike)
                    if seen:
                        session = session.model_copy(
                            update={
                                "deal": session.deal.model_copy(
                                    update={"catalog_seen": seen}
                                )
                            }
                        )
            except Exception as exc:
                logger.warning("No se pudo precargar catálogo en Turno 1 (fail-open): %s", exc)

        # Inicializa el buffer de mensajes en el primer paso del turno
        # (prefijo estático 100% constante arriba para maximizar KV prefix caching + ventana de 6 mensajes)
        if not llm_messages:
            system_prompt = build_sales_system_prompt(
                chat_id=session.chat_id,
                customer_name=state["customer_name"],
                customer_dni=state["customer_dni"],
                net_salary_ars=session.net_salary_ars,
                document_s3_url=session.document_s3_url,
                last_vision_summary=session.last_vision_summary,
                deal=session.deal,
            )
            llm_messages.append({"role": "system", "content": system_prompt})
            for m in session.messages[-HISTORY_WINDOW_MESSAGES:]:
                llm_messages.append({"role": m.role, "content": m.content})
            llm_messages.append({"role": "user", "content": state["user_message"]})

        step = await llm.reason_step(messages=llm_messages, tools=SALES_TOOLS)

        customer_name = state["customer_name"]
        customer_dni = state["customer_dni"]
        missing_fields: list[str] = []

        if step.tool_calls:
            # Si el LLM intenta crear un anuncio de venta, verificamos identidad + contacto real en state O en args
            for tc in step.tool_calls:
                if tc.name == "create_sales_lead":
                    arg_name = tc.arguments.get("customerName")
                    arg_dni = tc.arguments.get("customerDni")
                    arg_contact = tc.arguments.get("customerContact")
                    if not _is_valid_customer_name(customer_name):
                        customer_name = None
                    if not _is_valid_dni(customer_dni):
                        customer_dni = None
                    if arg_name and _is_valid_customer_name(str(arg_name)):
                        customer_name = " ".join(str(arg_name).strip().split())
                    if arg_dni and _is_valid_dni(str(arg_dni)):
                        customer_dni = re.sub(r"\D", "", str(arg_dni))

                    effective_contact = (
                        str(arg_contact).strip()
                        if _is_valid_contact(str(arg_contact) if arg_contact else None)
                        else (
                            session.deal.customer_contact
                            if _is_valid_contact(session.deal.customer_contact)
                            else None
                        )
                    )

                    if not customer_name:
                        missing_fields.append("nombre")
                    if not customer_dni:
                        missing_fields.append("dni")
                    if not _is_valid_contact(effective_contact):
                        missing_fields.append("contacto")

                    # Si es financiación propia de la agencia (cuotas sin tarjeta), exigir recibo subido en S3
                    req_installments = tc.arguments.get("installments")
                    req_fin_type = str(
                        tc.arguments.get("financingType")
                        or session.deal.financing_type
                        or "AGENCY_FINANCING"
                    ).upper()
                    is_agency_financing = (
                        req_installments is not None
                        and int(req_installments) > 0
                        and req_fin_type != "CREDIT_CARD"
                    )
                    # Guardrail estricto: financiación propia requiere BOLETA DE SUELDO verificada (S3 + sueldo neto);
                    # tarjeta de crédito o contado pasan sin recibo de sueldo.
                    if is_agency_financing and (
                        not session.document_s3_url or session.net_salary_ars is None
                    ):
                        missing_fields.append("recibo_sueldo")

                    # Guardamos contacto válido en sesión por si el guardrail frena solo por el recibo
                    if _is_valid_contact(effective_contact) and effective_contact != session.deal.customer_contact:
                        session = session.model_copy(
                            update={
                                "deal": session.deal.model_copy(
                                    update={"customer_contact": effective_contact}
                                )
                            }
                        )

            llm_messages.append(
                {
                    "role": "assistant",
                    "content": step.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                            },
                        }
                        for tc in step.tool_calls
                    ],
                }
            )
            return {
                "session": session,
                "llm_messages": llm_messages,
                "pending_tool_calls": step.tool_calls,
                "customer_name": customer_name,
                "customer_dni": customer_dni,
                "missing_identity_fields": missing_fields,
            }

        # Sin tool_calls: respuesta final en texto del agente
        reply_text = step.content.strip()
        new_messages = [
            *session.messages,
            ChatMessage(role="user", content=state["user_message"]),
            ChatMessage(role="assistant", content=reply_text),
        ]
        updated_session = session.model_copy(
            update={
                "messages": new_messages,
                "customer_name": customer_name,
                "customer_dni": customer_dni,
                "sales_lead_code": state["sales_lead_code"],
                "updated_at": datetime.now(timezone.utc),
            }
        )
        return {
            "session": updated_session,
            "llm_messages": llm_messages,
            "pending_tool_calls": [],
            "missing_identity_fields": [],
            "customer_name": customer_name,
            "customer_dni": customer_dni,
            "reply_text": reply_text,
        }

    return agent_reasoning_node
