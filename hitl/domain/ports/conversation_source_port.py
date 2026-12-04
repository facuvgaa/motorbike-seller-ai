from abc import ABC, abstractmethod
from typing import Any


class ConversationSourcePort(ABC):
    """Puerto para leer conversaciones guardadas (implementado contra sell_ai)."""

    @abstractmethod
    async def get_conversation(self, chat_id: str) -> dict[str, Any] | None:
        ...
