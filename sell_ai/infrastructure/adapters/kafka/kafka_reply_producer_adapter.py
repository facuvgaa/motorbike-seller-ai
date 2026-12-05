import asyncio
from collections import defaultdict
from typing import Any, AsyncGenerator

from aiokafka import AIOKafkaProducer

from sell_ai.domain.models.chat_model import ChatReply
from sell_ai.domain.ports.chat_notifier_port import ChatNotifierPort


class SseChatHub:
    """Hub SSE en memoria para empujar eventos (`status`, `token`, `reply`) al Front por chat_id."""

    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue[tuple[str, dict[str, Any]]]]] = defaultdict(list)

    async def publish_event(
        self,
        chat_id: str,
        event_name: str,
        payload: dict[str, Any],
    ) -> None:
        for queue in list(self._queues.get(chat_id, [])):
            await queue.put((event_name, payload))

    async def publish(self, reply: ChatReply) -> None:
        await self.publish_event(reply.chat_id, "reply", reply.model_dump(mode="json"))

    async def subscribe(self, chat_id: str) -> AsyncGenerator[tuple[str, dict[str, Any]], None]:
        queue: asyncio.Queue[tuple[str, dict[str, Any]]] = asyncio.Queue()
        self._queues[chat_id].append(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._queues[chat_id].remove(queue)
            if not self._queues[chat_id]:
                self._queues.pop(chat_id, None)


class KafkaChatNotifierAdapter(ChatNotifierPort):
    """Publica `ChatReply` en Kafka (`sell.replies`) y lo empujará al SseChatHub si existe."""

    def __init__(
        self,
        bootstrap_servers: str,
        replies_topic: str,
        sse_hub: SseChatHub | None = None,
    ) -> None:
        self._producer = AIOKafkaProducer(bootstrap_servers=bootstrap_servers)
        self._replies_topic = replies_topic
        self._sse_hub = sse_hub

    async def start(self) -> None:
        await self._producer.start()

    async def stop(self) -> None:
        await self._producer.stop()

    async def notify(self, reply: ChatReply) -> None:
        await self._producer.send_and_wait(
            topic=self._replies_topic,
            key=reply.chat_id.encode("utf-8"),
            value=reply.model_dump_json().encode("utf-8"),
        )
        if self._sse_hub is not None:
            await self._sse_hub.publish(reply)
