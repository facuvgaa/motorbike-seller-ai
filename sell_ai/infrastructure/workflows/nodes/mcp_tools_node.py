import asyncio
import json
import logging
from typing import Any

from sell_ai.domain.models.chat_model import LlmToolCall
from sell_ai.domain.ports.moto_catalog_port import MotoCatalogPort
from sell_ai.infrastructure.observability.langfuse_tracker import langfuse_tracker
from sell_ai.infrastructure.workflows.nodes.agent_reasoning_node import (
    format_catalog_entry,
)
from sell_ai.infrastructure.workflows.state.sales_workflow_state import (
    SalesWorkflowState,
)
from sell_ai.infrastructure.workflows.streaming import emit_status

logger = logging.getLogger(__name__)

_TOOL_STATUS_LABELS: dict[str, str] = {
    "search_motorbikes": "Consultando catálogo y stock en vivo...",
    "calculate_financing": "Calculando cuotas y patentamiento...",
    "create_sales_lead": "Registrando tu reserva...",
}


def make_mcp_tools_node(catalog: MotoCatalogPort):
    async def _run_single_tool(
        tc: LlmToolCall,
        state: SalesWorkflowState,
    ) -> tuple[dict[str, Any], str | None, dict[str, Any]]:
        session = state["session"]
        args = tc.arguments
        lead_code: str | None = None
        deal_patch: dict[str, Any] = {}

        with langfuse_tracker.observe_tool(tc.name, args) as tool_span:
            try:
                if tc.name == "search_motorbikes":
                    result: Any = await catalog.search_motorbikes(
                        brand=args.get("brand"),
                        model=args.get("model"),
                        max_displacement_cc=args.get("maxDisplacementCc"),
                        max_price_ars=args.get("maxPriceArs"),
                        only_in_stock=args.get("onlyInStock", True),
                    )
                    if isinstance(result, list):
                        seen = dict(session.deal.catalog_seen)
                        for bike in result:
                            if isinstance(bike, dict) and bike.get("id") is not None:
                                bid = int(bike["id"])
                                seen[bid] = format_catalog_entry(bike)
                        if seen != session.deal.catalog_seen:
                            deal_patch["catalog_seen"] = seen
                        if len(result) == 1 and isinstance(result[0], dict):
                            bike = result[0]
                            if bike.get("id") is not None:
                                deal_patch["motorbike_id"] = int(bike["id"])
                                deal_patch["motorbike_label"] = (
                                    f"{bike.get('brand', '')} {bike.get('model', '')} ({bike.get('year', '')})".strip()
                                )
                                if bike.get("priceArs") is not None:
                                    deal_patch["list_price_ars"] = float(bike["priceArs"])
                elif tc.name == "calculate_financing":
                    # Seguridad determinista: NUNCA aceptar un sueldo inventado por el LLM;
                    # solo se usa el sueldo neto verificado por `vision` en sesión.
                    raw_down_payment = args.get("downPaymentArs")
                    effective_down_payment = raw_down_payment
                    if (
                        raw_down_payment is not None
                        and not session.deal.down_payment_user_provided
                        and session.deal.down_payment_ars is not None
                        and abs(float(raw_down_payment) - session.deal.down_payment_ars) < 1.0
                    ):
                        # El LLM arrastró el anticipo mínimo automático del turno anterior:
                        # lo omitimos para que moto-ai recalcule el mínimo correcto del nuevo plan.
                        effective_down_payment = None

                    result = await catalog.calculate_financing(
                        motorbike_id=int(args["motorbikeId"]),
                        installments=int(args["installments"]),
                        financing_type=args.get("financingType"),
                        down_payment_ars=effective_down_payment,
                        net_salary_ars=session.net_salary_ars,
                        include_registration_in_financing=bool(
                            args.get("includeRegistrationInFinancing", False)
                        ),
                    )
                    if isinstance(result, dict):
                        if result.get("motorbikeId") is not None:
                            deal_patch["motorbike_id"] = int(result["motorbikeId"])
                        if result.get("motorbikeLabel"):
                            deal_patch["motorbike_label"] = str(result["motorbikeLabel"])
                        if result.get("listPriceArs") is not None:
                            deal_patch["list_price_ars"] = float(result["listPriceArs"])
                        if result.get("financingType"):
                            deal_patch["financing_type"] = str(result["financingType"])
                        if result.get("installments") is not None:
                            deal_patch["installments"] = int(result["installments"])
                        if result.get("downPaymentArs") is not None:
                            deal_patch["down_payment_ars"] = float(result["downPaymentArs"])
                        deal_patch["down_payment_user_provided"] = effective_down_payment is not None
                        if result.get("includeRegistrationInFinancing") is not None:
                            deal_patch["include_registration_in_financing"] = bool(
                                result["includeRegistrationInFinancing"]
                            )
                        if result.get("monthlyInstallmentArs") is not None:
                            deal_patch["monthly_installment_ars"] = float(
                                result["monthlyInstallmentArs"]
                            )
                        if result.get("onRoadPriceArs") is not None:
                            deal_patch["on_road_price_ars"] = float(result["onRoadPriceArs"])
                        if result.get("totalCashUpfrontArs") is not None:
                            deal_patch["total_cash_upfront_ars"] = float(
                                result["totalCashUpfrontArs"]
                            )
                        if result.get("eligibility"):
                            deal_patch["eligibility"] = str(result["eligibility"])
                        if result.get("motorbikeId") is not None:
                            q_bid = int(result["motorbikeId"])
                            q_label = str(result.get("motorbikeLabel") or f"Moto #{q_bid}")
                            q_fin = str(result.get("financingType") or args.get("financingType") or "")
                            q_inst = result.get("installments")
                            q_parts = [f"{q_label} ({q_fin} {q_inst} cuotas)".strip()]
                            if result.get("listPriceArs") is not None:
                                q_parts.append(f"lista=${float(result['listPriceArs']):,.0f}")
                            reg_fee = result.get("registrationCostArs")
                            forms_fee = result.get("formsAndPrepArs")
                            if reg_fee is not None and forms_fee is not None:
                                q_parts.append(
                                    f"patentamiento=${float(reg_fee):,.0f} + formularios=${float(forms_fee):,.0f}"
                                )
                            if result.get("onRoadPriceArs") is not None:
                                q_parts.append(f"puesto_en_calle=${float(result['onRoadPriceArs']):,.0f}")
                            if result.get("downPaymentArs") is not None:
                                q_parts.append(f"anticipo=${float(result['downPaymentArs']):,.0f}")
                            if result.get("monthlyInstallmentArs") is not None:
                                q_parts.append(f"cuota=${float(result['monthlyInstallmentArs']):,.2f}")
                            if result.get("totalCashUpfrontArs") is not None:
                                q_parts.append(f"en_mano=${float(result['totalCashUpfrontArs']):,.0f}")
                            if result.get("totalPayableArs") is not None:
                                q_parts.append(f"total_final=${float(result['totalPayableArs']):,.0f}")
                            quotes = dict(session.deal.quotes_by_bike)
                            quotes[q_bid] = " | ".join(q_parts)
                            deal_patch["quotes_by_bike"] = quotes
                elif tc.name == "create_sales_lead":
                    requested_bike_id = int(args["motorbikeId"])
                    # Guardrail determinista: impide reservar una moto que nunca se vio o no coincide con la cotizada
                    if session.deal.catalog_seen and requested_bike_id not in session.deal.catalog_seen:
                        raise ValueError(
                            f"motorbikeId={requested_bike_id} no fue consultado en esta charla. "
                            f"IDs válidos vistos: {session.deal.catalog_seen}. "
                            "Corregí el motorbikeId antes de crear la reserva."
                        )

                    obs = args.get("observations") or ""
                    if state["customer_dni"] and state["customer_dni"] not in obs:
                        obs = f"DNI: {state['customer_dni']}. {obs}".strip()

                    raw_contact = args.get("customerContact")
                    effective_contact = (
                        str(raw_contact).strip()
                        if raw_contact and not str(raw_contact).strip().lower().startswith("chat-")
                        else session.deal.customer_contact
                    )
                    if effective_contact:
                        deal_patch["customer_contact"] = effective_contact

                    result = await catalog.create_sales_lead(
                        idempotency_key=args.get("idempotencyKey")
                        or f"{session.chat_id}-{requested_bike_id}-{args.get('installments', 0)}",
                        chat_id=session.chat_id,
                        motorbike_id=requested_bike_id,
                        customer_accepted=bool(args["customerAccepted"]),
                        installments=args.get("installments"),
                        financing_type=args.get("financingType"),
                        down_payment_ars=args.get("downPaymentArs"),
                        net_salary_ars=session.net_salary_ars,
                        include_registration_in_financing=bool(
                            args.get("includeRegistrationInFinancing", False)
                        ),
                        customer_name=state["customer_name"] or args.get("customerName"),
                        customer_contact=effective_contact,
                        document_s3_url=session.document_s3_url,
                        observations=obs,
                    )
                    if isinstance(result, dict):
                        lead_code = result.get("code")
                else:
                    raise ValueError(f"Tool desconocida: {tc.name}")

                tool_span.update(output=result)
                content = json.dumps(result, ensure_ascii=False)
            except Exception as exc:
                logger.warning("Error ejecutando MCP tool %s: %s", tc.name, exc)
                tool_span.update(level="ERROR", status_message=str(exc))
                content = json.dumps({"error": str(exc)}, ensure_ascii=False)

        return ({"role": "tool", "tool_call_id": tc.id, "content": content}, lead_code, deal_patch)

    async def mcp_tools_node(state: SalesWorkflowState) -> dict:
        """Ejecuta todas las tool_calls MCP en paralelo con asyncio.gather y actualiza DealDraft."""
        calls = state["pending_tool_calls"]
        if calls:
            label = _TOOL_STATUS_LABELS.get(calls[0].name, "Consultando información...")
            await emit_status(label)
        results = await asyncio.gather(*(_run_single_tool(tc, state) for tc in calls))

        llm_messages = list(state["llm_messages"])
        lead_code = state["sales_lead_code"]
        merged_deal_patch: dict[str, Any] = {}
        merged_catalog = dict(state["session"].deal.catalog_seen)
        merged_quotes = dict(state["session"].deal.quotes_by_bike)
        for tool_msg, maybe_code, deal_patch in results:
            llm_messages.append(tool_msg)
            if maybe_code:
                lead_code = maybe_code
            if deal_patch:
                if "catalog_seen" in deal_patch:
                    merged_catalog.update(deal_patch["catalog_seen"])
                if "quotes_by_bike" in deal_patch:
                    merged_quotes.update(deal_patch["quotes_by_bike"])
                merged_deal_patch.update(deal_patch)
        if "catalog_seen" in merged_deal_patch:
            merged_deal_patch["catalog_seen"] = merged_catalog
        if "quotes_by_bike" in merged_deal_patch:
            merged_deal_patch["quotes_by_bike"] = merged_quotes

        session = state["session"]
        if merged_deal_patch:
            updated_deal = session.deal.model_copy(update=merged_deal_patch)
            session = session.model_copy(update={"deal": updated_deal})

        return {
            "session": session,
            "llm_messages": llm_messages,
            "pending_tool_calls": [],
            "tool_round": state["tool_round"] + 1,
            "sales_lead_code": lead_code,
        }

    return mcp_tools_node
