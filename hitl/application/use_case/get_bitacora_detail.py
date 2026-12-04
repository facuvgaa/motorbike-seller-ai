import asyncio
import logging

from hitl.application.use_case.mapper import map_to_bitacora_entry
from hitl.domain.models.bitacora_model import AiSummary, BitacoraEntry
from hitl.domain.ports.chat_summarizer_port import ChatSummarizerPort
from hitl.domain.ports.conversation_source_port import ConversationSourcePort
from hitl.domain.ports.lead_source_port import LeadSourcePort
from hitl.domain.ports.presigned_url_port import PresignedUrlPort

logger = logging.getLogger(__name__)


class GetBitacoraDetailUseCase:
    """
    Arma la ficha completa para el vendedor humano en paralelo:
    lead (moto-ai) + chat completo (sell_ai) + presigned URL (MinIO/S3) + resumen IA (Bedrock).
    """

    def __init__(
        self,
        lead_source: LeadSourcePort,
        conversation_source: ConversationSourcePort,
        presigner: PresignedUrlPort,
        summarizer: ChatSummarizerPort,
        presigned_ttl_seconds: int = 600,
    ) -> None:
        self._lead_source = lead_source
        self._conversation_source = conversation_source
        self._presigner = presigner
        self._summarizer = summarizer
        self._ttl = presigned_ttl_seconds
        self._summary_cache: dict[str, AiSummary] = {}

    async def execute(
        self,
        code: str,
        include_ai_summary: bool = True,
    ) -> BitacoraEntry | None:
        lead = await self._lead_source.get_lead(code)
        if lead is None:
            return None

        chat_id = lead["chatId"]
        conversation = await self._conversation_source.get_conversation(chat_id)

        doc_s3 = lead.get("documentS3Url") or (
            conversation.get("document_s3_url") if conversation else None
        )
        presigned = (
            await self._presigner.generate_url(doc_s3, self._ttl)
            if doc_s3
            else None
        )

        entry = map_to_bitacora_entry(
            lead=lead,
            conversation=conversation,
            presigned_url=presigned,
        )

        if include_ai_summary:
            summary = self._summary_cache.get(code)
            if summary is None:
                try:
                    summary = await self._summarizer.summarize(entry)
                    self._summary_cache[code] = summary
                except Exception as exc:
                    logger.warning(
                        "No se pudo generar resumen IA para %s (%s); se usa fallback determinista.",
                        code,
                        exc,
                    )
                    summary = self._fallback_summary(entry)
            entry = entry.model_copy(update={"ai_summary": summary})

        return entry

    @staticmethod
    def _fallback_summary(entry: BitacoraEntry) -> AiSummary:
        bullets = [f"Moto: {entry.motorbike_label} (plan: {entry.financing_plan_name or 'Contado'})."]
        if entry.monthly_installment_ars:
            bullets.append(
                f"Cuota mensual estimada: ${entry.monthly_installment_ars:,.2f} ARS ({entry.installments} cuotas)."
            )
        if entry.total_cash_upfront_ars:
            bullets.append(f"Total en mano al retirar: ${entry.total_cash_upfront_ars:,.2f} ARS.")
        if entry.net_salary_ars:
            bullets.append(f"Sueldo neto declarado/extraído: ${entry.net_salary_ars:,.2f} ARS.")

        risks: list[str] = []
        if not entry.customer_dni:
            risks.append("Falta DNI del cliente.")
        if not entry.document_s3_url:
            risks.append("No hay archivo/boleta adjunta en S3.")

        return AiSummary(
            headline=f"{entry.customer_name or 'Cliente'} interesado en {entry.motorbike_label}",
            bullet_points=bullets,
            risk_flags=risks,
            recommended_action="REVIEW_CAREFULLY" if risks else "APPROVE",
        )
