from abc import ABC, abstractmethod

from vision.domain.models.vision_events import (
    VisionCompletedEvent,
    VisionRequestedEvent,
)


class EventPublisherPort(ABC):
    @abstractmethod
    async def publish_requested(self, event: VisionRequestedEvent) -> None:
        ...

    @abstractmethod
    async def publish_completed(self, event: VisionCompletedEvent) -> None:
        ...