import re
from typing import Any

from hitl.domain.models.bitacora_model import BitacoraEntry, BitacoraMessage

_DNI_OBS_RE = re.compile(r"DNI:\s*(\d{7,8})", re.IGNORECASE)


def map_to_bitacora_entry(
    lead: dict[str, Any],
    conversation: dict[str, Any] | None = None,
    presigned_url: str | None = None,
) -> BitacoraEntry:
    conv = conversation or {}
    raw_messages = conv.get("messages") or []
    messages = [
        BitacoraMessage(
            role=m["role"],
            content=m["content"],
            created_at=m.get("created_at"),
        )
        for m in raw_messages
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]

    observations = lead.get("observations")
    customer_dni = conv.get("customer_dni")
    if not customer_dni and observations:
        match = _DNI_OBS_RE.search(observations)
        if match:
            customer_dni = match.group(1)

    customer_name = lead.get("customerName") or conv.get("customer_name")
    doc_s3 = lead.get("documentS3Url") or conv.get("document_s3_url")

    return BitacoraEntry(
        code=lead["code"],
        status=lead.get("status", "PENDING_HUMAN_REVIEW"),
        chat_id=lead["chatId"],
        motorbike_id=lead["motorbikeId"],
        motorbike_label=lead.get("motorbikeLabel", ""),
        financing_plan_name=lead.get("financingPlanName"),
        installments=lead.get("installments"),
        list_price_ars=lead.get("listPriceArs"),
        registration_total_ars=lead.get("registrationTotalArs"),
        on_road_price_ars=lead.get("onRoadPriceArs"),
        include_registration_in_financing=bool(
            lead.get("includeRegistrationInFinancing", False)
        ),
        down_payment_ars=lead.get("downPaymentArs"),
        total_cash_upfront_ars=lead.get("totalCashUpfrontArs"),
        monthly_installment_ars=lead.get("monthlyInstallmentArs"),
        net_salary_ars=lead.get("netSalaryArs") or conv.get("net_salary_ars"),
        customer_accepted=bool(lead.get("customerAccepted", False)),
        stock_reserved=bool(lead.get("stockReserved", False)),
        customer_name=customer_name,
        customer_dni=customer_dni,
        customer_contact=lead.get("customerContact"),
        document_s3_url=doc_s3,
        document_presigned_url=presigned_url,
        observations=observations,
        reviewed_by=lead.get("reviewedBy"),
        human_notes=lead.get("humanNotes"),
        created_at=lead.get("createdAt"),
        reviewed_at=lead.get("reviewedAt"),
        messages=messages,
    )
