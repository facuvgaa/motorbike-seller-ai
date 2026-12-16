import asyncio
from collections import defaultdict
import json
import logging
from typing import Any, AsyncGenerator

from aiokafka import AIOKafkaProducer
import redis.asyncio as aioredis

from sell_ai.domain.models.chat_model import ChatReply
from sell_ai.domain.ports.chat_notifier_port import ChatNotifierPort

logger = logging.getLogger(__name__)


class SseChatHub:
    """
    Hub SSE distribuido (100% stateless horizontal):
    - Con `redis_url`: usa Redis Pub/Sub (`motobike:sse:<chat_id>`) para que cualquier réplica de `sell_ai`
      que consuma Kafka entregue eventos `status`, `token` y `reply` a la réplica donde está conectado el cliente.
    - Sin `redis_url` (tests unitarios): usa colas `asyncio.Queue` en memoria.
    """

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis_url = redis_url
        self._redis: aioredis.Redis | None = (
            aioredis.from_url(redis_url, decode_responses=True) if redis_url else None
        )
        self._queues: dict[str, list[asyncio.Queue[tuple[str, dict[str, Any]]]]] = defaultdict(list)

    @staticmethod
    def _channel(chat_id: str) -> str:
        return f"motobike:sse:{chat_id}"

    async def publish_event(
        self,
        chat_id: str,
        event_name: str,
        payload: dict[str, Any],
    ) -> None:
        if self._redis is not None:
            envelope = json.dumps({"event": event_name, "payload": payload}, ensure_ascii=False)
            await self._redis.publish(self._channel(chat_id), envelope)
            return

        for queue in list(self._queues.get(chat_id, [])):
            await queue.put((event_name, payload))

    async def publish(self, reply: ChatReply) -> None:
        await self.publish_event(reply.chat_id, "reply", reply.model_dump(mode="json"))

    async def subscribe(self, chat_id: str) -> AsyncGenerator[tuple[str, dict[str, Any]], None]:
        if self._redis is not None:
            pubsub = self._redis.pubsub()
            channel = self._channel(chat_id)
            await pubsub.subscribe(channel)
            try:
                async for msg in pubsub.listen():
                    if msg.get("type") != "message":
                        continue
                    try:
                        parsed = json.loads(msg["data"])
                        yield parsed["event"], parsed["payload"]
                    except Exception:
                        logger.warning("Mensaje Pub/Sub SSE inválido en %s", channel)
            finally:
                await pubsub.unsubscribe(channel)
                await pubsub.aclose()
            return

        queue: asyncio.Queue[tuple[str, dict[str, Any]]] = asyncio.Queue()
        self._queues[chat_id].append(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._queues[chat_id].remove(queue)
            if not self._queues[chat_id]:
                self._queues.pop(chat_id, None)

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()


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
