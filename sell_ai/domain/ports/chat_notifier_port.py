from abc import ABC, abstractmethod

from sell_ai.domain.models.chat_model import ChatReply


class ChatNotifierPort(ABC):
    """Puerto para despachar respuestas salientes (Kafka `sell.replies` y/o SSE hacia el Front)."""

    @abstractmethod
    async def notify(self, reply: ChatReply) -> None:
        ...
