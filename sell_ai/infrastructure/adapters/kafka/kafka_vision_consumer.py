import json
import logging
from typing import Any

from aiokafka import AIOKafkaConsumer

from sell_ai.application.commands.command import HandleSalesTurnCommand
from sell_ai.application.use_case.handle_sales_turn import HandleSalesTurnUseCase
from sell_ai.domain.models.chat_model import VisionContext

logger = logging.getLogger(__name__)


class KafkaVisionResultsConsumer:
    """Escucha `vision.results` en Kafka, arma VisionContext y dispara HandleSalesTurnUseCase."""

    def __init__(
        self,
        bootstrap_servers: str,
        topic: str,
        group_id: str,
        use_case: HandleSalesTurnUseCase,
    ) -> None:
        self._consumer = AIOKafkaConsumer(
            topic,
            bootstrap_servers=bootstrap_servers,
            group_id=group_id,
            auto_offset_reset="earliest",
        )
        self._use_case = use_case

    @staticmethod
    def parse_vision_event(raw_bytes: bytes) -> HandleSalesTurnCommand | None:
        payload: dict[str, Any] = json.loads(raw_bytes.decode("utf-8"))
        chat_id = payload.get("chat_id")
        if not chat_id:
            return None

        status = payload.get("status")
        analysis = payload.get("analysis") or {}
        if status != "OK" or not analysis:
            vision_ctx = VisionContext(
                event_id=payload.get("event_id", ""),
                image_id=payload.get("image_id", ""),
                doc_type="NO_LEGIBLE",
                es_legible=False,
                confidence=0.0,
                resumen=payload.get("error_message") or "No se pudo analizar el archivo.",
            )
        else:
            boleta = analysis.get("boleta_sueldo") or {}
            moto = analysis.get("moto") or {}
            dni = analysis.get("dni") or {}
            vision_ctx = VisionContext(
                event_id=payload.get("event_id", ""),
                image_id=payload.get("image_id", ""),
                doc_type=analysis.get("doc_type", "OTRO"),
                es_legible=bool(analysis.get("es_legible", False)),
                confidence=float(analysis.get("confidence", 0.0)),
                resumen=analysis.get("resumen", ""),
                net_salary_ars=boleta.get("sueldo_neto"),
                moto_marca=moto.get("marca"),
                moto_modelo=moto.get("modelo"),
                customer_name=dni.get("nombre_completo"),
                customer_dni=dni.get("numero_documento"),
                raw_data=analysis,
            )

        return HandleSalesTurnCommand(
            chat_id=chat_id,
            user_message=payload.get("user_message"),
            vision_context=vision_ctx,
            notify_async=True,
        )

    async def run(self) -> None:
        await self._consumer.start()
        logger.info("Worker sell_ai escuchando `vision.results` en Kafka...")
        try:
            async for msg in self._consumer:
                try:
                    command = self.parse_vision_event(msg.value)
                    if command is None:
                        continue
                    reply = await self._use_case.execute(command)
                    logger.info(
                        "Respondido chat_id=%s lead=%s completed=%s",
                        reply.chat_id,
                        reply.sales_lead_code,
                        reply.conversation_completed,
                    )
                except Exception:
                    logger.exception("Error procesando evento de vision.results")
        finally:
            await self._consumer.stop()
