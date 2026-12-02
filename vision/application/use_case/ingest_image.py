from vision.application.commands.command import IngestImageCommand
from vision.domain.models.vision_events import VisionRequestedEvent
from vision.domain.ports.event_publisher_port import EventPublisherPort
from vision.domain.ports.image_storage_port import ImageStoragePort


class IngestImageUseCase:
    def __init__(
        self,
        storage: ImageStoragePort,
        publisher: EventPublisherPort,
    ) -> None:
        self._storage = storage
        self._publisher = publisher

    async def execute(self, command: IngestImageCommand) -> VisionRequestedEvent:
        image_id = await self._storage.upload(
            data=command.image_bytes,
            mime_type=command.mime_type,
        )

        event = VisionRequestedEvent(
            chat_id=command.chat_id,
            image_id=image_id,
            mime_type=command.mime_type,
            user_message=command.user_message,
        )

        await self._publisher.publish_requested(event)
        return event
