from abc import ABC, abstractmethod

from sell_ai.domain.models.chat_model import ConversationSession


class ConversationRepositoryPort(ABC):
    """Puerto de persistencia duradera de conversaciones (implementado con PostgreSQL)."""

    @abstractmethod
    async def save(self, session: ConversationSession) -> None:
        ...

    @abstractmethod
    async def get_by_chat_id(self, chat_id: str) -> ConversationSession | None:
        ...

    @abstractmethod
    async def list_recent(self, limit: int = 50) -> list[ConversationSession]:
        ...
