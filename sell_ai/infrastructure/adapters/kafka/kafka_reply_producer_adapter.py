import asyncio
from collections import defaultdict
from typing import AsyncGenerator

from aiokafka import AIOKafkaProducer

from sell_ai.domain.models.chat_model import ChatReply
from sell_ai.domain.ports.chat_notifier_port import ChatNotifierPort


class SseChatHub:
    """Hub SSE en memoria para empujar respuestas en tiempo real al Front por chat_id."""

    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue[ChatReply]]] = defaultdict(list)

    async def publish(self, reply: ChatReply) -> None:
        for queue in list(self._queues.get(reply.chat_id, [])):
            await queue.put(reply)

    async def subscribe(self, chat_id: str) -> AsyncGenerator[ChatReply, None]:
        queue: asyncio.Queue[ChatReply] = asyncio.Queue()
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
