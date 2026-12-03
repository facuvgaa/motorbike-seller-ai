from abc import ABC, abstractmethod

from sell_ai.domain.models.chat_model import ConversationSession


class SessionMemoryPort(ABC):
    """Puerto de memoria caliente de sesión (implementado con Redis)."""

    @abstractmethod
    async def get(self, chat_id: str) -> ConversationSession | None:
        ...

    @abstractmethod
    async def save(self, session: ConversationSession) -> None:
        ...

    @abstractmethod
    async def delete(self, chat_id: str) -> None:
        ...
