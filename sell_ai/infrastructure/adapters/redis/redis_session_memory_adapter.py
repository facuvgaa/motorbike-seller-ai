import redis.asyncio as aioredis

from sell_ai.domain.models.chat_model import ConversationSession
from sell_ai.domain.ports.session_memory_port import SessionMemoryPort


class RedisSessionMemoryAdapter(SessionMemoryPort):
    """Guarda la memoria caliente de cada conversación en Redis con TTL."""

    def __init__(self, redis_url: str, ttl_seconds: int = 3600) -> None:
        self._redis = aioredis.from_url(redis_url, decode_responses=True)
        self._ttl_seconds = ttl_seconds

    @staticmethod
    def _key(chat_id: str) -> str:
        return f"sell_ai:session:{chat_id}"

    async def get(self, chat_id: str) -> ConversationSession | None:
        raw = await self._redis.get(self._key(chat_id))
        if not raw:
            return None
        return ConversationSession.model_validate_json(raw)

    async def save(self, session: ConversationSession) -> None:
        await self._redis.set(
            self._key(session.chat_id),
            session.model_dump_json(),
            ex=self._ttl_seconds,
        )

    async def delete(self, chat_id: str) -> None:
        await self._redis.delete(self._key(chat_id))

    async def close(self) -> None:
        await self._redis.aclose()
