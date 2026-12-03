import asyncio
import json
import logging
from typing import Any

from sell_ai.domain.models.chat_model import LlmToolCall
from sell_ai.domain.ports.moto_catalog_port import MotoCatalogPort
from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)

logger = logging.getLogger(__name__)


def make_mcp_tools_node(catalog: MotoCatalogPort):
    async def _run_single_tool(
        tc: LlmToolCall,
        state: SalesWorkflowState,
    ) -> tuple[dict[str, Any], str | None]:
        session = state["session"]
        args = tc.arguments
        lead_code: str | None = None

        try:
            if tc.name == "search_motorbikes":
                result: Any = await catalog.search_motorbikes(
                    brand=args.get("brand"),
                    model=args.get("model"),
                    max_displacement_cc=args.get("maxDisplacementCc"),
                    max_price_ars=args.get("maxPriceArs"),
                    only_in_stock=args.get("onlyInStock", True),
                )
            elif tc.name == "calculate_financing":
                result = await catalog.calculate_financing(
                    motorbike_id=int(args["motorbikeId"]),
                    installments=int(args["installments"]),
                    down_payment_ars=args.get("downPaymentArs"),
                    net_salary_ars=args.get("netSalaryArs") or session.net_salary_ars,
                    include_registration_in_financing=bool(
                        args.get("includeRegistrationInFinancing", False)
                    ),
                )
            elif tc.name == "create_sales_lead":
                obs = args.get("observations") or ""
                if state["customer_dni"] and state["customer_dni"] not in obs:
                    obs = f"DNI: {state['customer_dni']}. {obs}".strip()

                result = await catalog.create_sales_lead(
                    idempotency_key=args.get("idempotencyKey")
                    or f"{session.chat_id}-{args['motorbikeId']}-{args.get('installments', 0)}",
                    chat_id=session.chat_id,
                    motorbike_id=int(args["motorbikeId"]),
                    customer_accepted=bool(args["customerAccepted"]),
                    installments=args.get("installments"),
                    down_payment_ars=args.get("downPaymentArs"),
                    net_salary_ars=args.get("netSalaryArs") or session.net_salary_ars,
                    include_registration_in_financing=bool(
                        args.get("includeRegistrationInFinancing", False)
                    ),
                    customer_name=state["customer_name"] or args.get("customerName"),
                    customer_contact=args.get("customerContact"),
                    document_s3_url=args.get("documentS3Url") or session.document_s3_url,
                    observations=obs,
                )
                if isinstance(result, dict):
                    lead_code = result.get("code")
            else:
                raise ValueError(f"Tool desconocida: {tc.name}")

            content = json.dumps(result, ensure_ascii=False)
        except Exception as exc:
            logger.warning("Error ejecutando MCP tool %s: %s", tc.name, exc)
            content = json.dumps({"error": str(exc)}, ensure_ascii=False)

        return ({"role": "tool", "tool_call_id": tc.id, "content": content}, lead_code)

    async def mcp_tools_node(state: SalesWorkflowState) -> dict:
        """Ejecuta todas las tool_calls MCP en paralelo con asyncio.gather."""
        calls = state["pending_tool_calls"]
        results = await asyncio.gather(*(_run_single_tool(tc, state) for tc in calls))

        llm_messages = list(state["llm_messages"])
        lead_code = state["sales_lead_code"]
        for tool_msg, maybe_code in results:
            llm_messages.append(tool_msg)
            if maybe_code:
                lead_code = maybe_code

        return {
            "llm_messages": llm_messages,
            "pending_tool_calls": [],
            "tool_round": state["tool_round"] + 1,
            "sales_lead_code": lead_code,
        }

    return mcp_tools_node
