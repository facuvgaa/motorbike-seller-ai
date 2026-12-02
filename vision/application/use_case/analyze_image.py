import logging

from vision.application.commands.command import AnalyzeImageCommand
from vision.domain.models.vision_events import VisionCompletedEvent
from vision.domain.ports.analyzer_port import VisionAnalyzerPort
from vision.domain.ports.event_publisher_port import EventPublisherPort
from vision.domain.ports.image_storage_port import ImageStoragePort

logger = logging.getLogger(__name__)


class AnalyzeImageUseCase:
    def __init__(
        self,
        storage: ImageStoragePort,
        analyzer: VisionAnalyzerPort,
        publisher: EventPublisherPort,
    ) -> None:
        self._storage = storage
        self._analyzer = analyzer
        self._publisher = publisher

    async def execute(self, command: AnalyzeImageCommand) -> VisionCompletedEvent:
        try:
            image_bytes = await self._storage.download(command.image_id)

            analysis = await self._analyzer.analyze(
                image_bytes=image_bytes,
                mime_type=command.mime_type,
                user_message=command.user_message,
            )

            completed = VisionCompletedEvent(
                event_id=command.event_id,
                chat_id=command.chat_id,
                image_id=command.image_id,
                user_message=command.user_message,
                status="OK",
                analysis=analysis,
            )
        except Exception as exc:
            logger.exception("Error analizando event_id=%s", command.event_id)
            completed = VisionCompletedEvent(
                event_id=command.event_id,
                chat_id=command.chat_id,
                image_id=command.image_id,
                user_message=command.user_message,
                status="ERROR",
                error_message=str(exc),
            )

        await self._publisher.publish_completed(completed)
        return completed