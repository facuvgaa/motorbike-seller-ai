import logging

from aiokafka import AIOKafkaConsumer

from vision.application.commands.command import AnalyzeImageCommand
from vision.application.use_case.analyze_image import AnalyzeImageUseCase
from vision.domain.models.vision_events import VisionRequestedEvent
from vision.infrastructure.observability.langfuse_tracker import langfuse_tracker

logger = logging.getLogger(__name__)


class KafkaVisionConsumer:
    def __init__(
        self,
        bootstrap_servers: str,
        topic: str,
        group_id: str,
        use_case: AnalyzeImageUseCase,
    ) -> None:
        self._consumer = AIOKafkaConsumer(
            topic,
            bootstrap_servers=bootstrap_servers,
            group_id=group_id,
            auto_offset_reset="earliest",
        )
        self._use_case = use_case

    async def run(self) -> None:
        await self._consumer.start()
        logger.info("Worker de vision escuchando Kafka...")
        try:
            async for msg in self._consumer:
                try:
                    event = VisionRequestedEvent.model_validate_json(msg.value)
                except Exception:
                    logger.exception("Mensaje inválido en Kafka, se descarta.")
                    continue

                command = AnalyzeImageCommand.from_event(event)
                with langfuse_tracker.trace_vision_job(
                    chat_id=event.chat_id,
                    event_id=event.event_id,
                    image_id=event.image_id,
                    mime_type=event.mime_type,
                    user_message=event.user_message,
                ) as span:
                    result = await self._use_case.execute(command)
                    if result.status == "OK":
                        span.update(
                            output={
                                "status": result.status,
                                "doc_type": result.analysis.doc_type if result.analysis else None,
                            }
                        )
                    else:
                        span.update(
                            level="ERROR",
                            status_message=result.error_message,
                            output={"status": result.status, "error": result.error_message},
                        )
                logger.info(
                    "Procesado event_id=%s chat_id=%s status=%s",
                    result.event_id,
                    result.chat_id,
                    result.status,
                )
        finally:
            await self._consumer.stop()
