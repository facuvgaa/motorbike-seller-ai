from aiokafka import AIOKafkaProducer

from vision.domain.models.vision_events import (
    VisionCompletedEvent,
    VisionRequestedEvent,
)
from vision.domain.ports.event_publisher_port import EventPublisherPort


class KafkaEventPublisherAdapter(EventPublisherPort):
    def __init__(
        self,
        bootstrap_servers: str,
        requests_topic: str,
        results_topic: str,
    ) -> None:
        self._producer = AIOKafkaProducer(bootstrap_servers=bootstrap_servers)
        self._requests_topic = requests_topic
        self._results_topic = results_topic

    async def start(self) -> None:
        await self._producer.start()

    async def stop(self) -> None:
        await self._producer.stop()

    async def publish_requested(self, event: VisionRequestedEvent) -> None:
        await self._producer.send_and_wait(
            topic=self._requests_topic,
            key=event.chat_id.encode("utf-8"),
            value=event.model_dump_json().encode("utf-8"),
        )

    async def publish_completed(self, event: VisionCompletedEvent) -> None:
        await self._producer.send_and_wait(
            topic=self._results_topic,
            key=event.chat_id.encode("utf-8"),
            value=event.model_dump_json().encode("utf-8"),
        )
