import json
from datetime import datetime, timezone
from typing import Any

from sell_ai.domain.models.chat_model import ChatMessage
from sell_ai.domain.ports.sales_llm_port import SalesLlmPort
from sell_ai.domain.prompts.sales_prompt import build_sales_system_prompt
from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)

SALES_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_motorbikes",
            "description": (
                "Busca motos en el catálogo real de la concesionaria por marca, modelo, "
                "cilindrada máxima en cc, precio máximo en ARS y stock disponible."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "brand": {"type": "string"},
                    "model": {"type": "string"},
                    "maxDisplacementCc": {"type": "integer"},
                    "maxPriceArs": {"type": "number"},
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
                "Calcula financiación (6, 12, 18 o 24 cuotas), patentamiento, formularios, "
                "precio puesto en calle y evaluación del 30% del sueldo neto."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "motorbikeId": {"type": "integer"},
                    "installments": {"type": "integer", "enum": [6, 12, 18, 24]},
                    "downPaymentArs": {"type": "number"},
                    "netSalaryArs": {"type": "number"},
                    "includeRegistrationInFinancing": {"type": "boolean"},
                },
                "required": ["motorbikeId", "installments"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_sales_lead",
            "description": (
                "Crea un anuncio de venta Human-in-the-Loop para que un asesor humano cierre la operación. "
                "Requiere nombre completo y DNI del cliente."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "idempotencyKey": {"type": "string"},
                    "chatId": {"type": "string"},
                    "motorbikeId": {"type": "integer"},
                    "installments": {"type": "integer"},
                    "downPaymentArs": {"type": "number"},
                    "netSalaryArs": {"type": "number"},
                    "includeRegistrationInFinancing": {"type": "boolean"},
                    "customerAccepted": {"type": "boolean"},
                    "customerName": {"type": "string"},
                    "customerDni": {"type": "string"},
                    "customerContact": {"type": "string"},
                    "documentS3Url": {"type": "string"},
                    "observations": {"type": "string"},
                },
                "required": ["idempotencyKey", "chatId", "motorbikeId", "customerAccepted"],
            },
        },
    },
]


def make_agent_reasoning_node(llm: SalesLlmPort):
    async def agent_reasoning_node(state: SalesWorkflowState) -> dict:
        session = state["session"]
        llm_messages = list(state["llm_messages"])

        # Inicializa el buffer de mensajes en el primer paso del turno
        if not llm_messages:
            system_prompt = build_sales_system_prompt(
                chat_id=session.chat_id,
                customer_name=state["customer_name"],
                customer_dni=state["customer_dni"],
                net_salary_ars=session.net_salary_ars,
                document_s3_url=session.document_s3_url,
                last_vision_summary=session.last_vision_summary,
            )
            llm_messages.append({"role": "system", "content": system_prompt})
            for m in session.messages[-16:]:
                llm_messages.append({"role": m.role, "content": m.content})
            llm_messages.append({"role": "user", "content": state["user_message"]})

        step = await llm.reason_step(messages=llm_messages, tools=SALES_TOOLS)

        customer_name = state["customer_name"]
        customer_dni = state["customer_dni"]
        missing_fields: list[str] = []

        if step.tool_calls:
            # Si el LLM intenta crear un anuncio de venta, verificamos identidad en state O en args
            for tc in step.tool_calls:
                if tc.name == "create_sales_lead":
                    arg_name = tc.arguments.get("customerName")
                    arg_dni = tc.arguments.get("customerDni")
                    if arg_name and str(arg_name).strip():
                        customer_name = str(arg_name).strip()
                    if arg_dni and str(arg_dni).strip():
                        customer_dni = str(arg_dni).replace(".", "").strip()

                    if not customer_name:
                        missing_fields.append("nombre")
                    if not customer_dni:
                        missing_fields.append("dni")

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
