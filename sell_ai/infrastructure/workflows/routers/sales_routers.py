from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)


def route_after_vision(state: SalesWorkflowState) -> str:
    if state["unreadable_image"]:
        return "ask_better_photo"
    return "agent_reasoning"


def route_after_agent(state: SalesWorkflowState) -> str:
    # Guardrail determinista: si quiso crear anuncio de venta pero faltan nombre o DNI -> frena y pide datos
    if state["missing_identity_fields"]:
        return "request_missing_identity"

    # Ciclo ReAct: ejecuta tool_calls en paralelo mientras no supere el máximo de rondas
    if state["pending_tool_calls"] and state["tool_round"] < state["max_tool_rounds"]:
        return "mcp_tools"

    # Si en este turno se generó un anuncio de venta HITL -> cierra conversación para archivar en Postgres
    prev_code = state["session"].sales_lead_code
    if state["sales_lead_code"] and state["session"].status != "COMPLETED":
        if prev_code is None or state["sales_lead_code"] == prev_code:
            return "finalize_sale"

    return "end"
