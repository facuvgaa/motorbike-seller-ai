from datetime import datetime, timezone

from sell_ai.application.commands.command import CloseConversationCommand
from sell_ai.domain.models.chat_model import ConversationSession
from sell_ai.domain.ports.conversation_repository_port import ConversationRepositoryPort
from sell_ai.domain.ports.session_memory_port import SessionMemoryPort


class CloseConversationUseCase:
    """Cierra explícitamente una conversación: la guarda en Postgres y limpia Redis."""

    def __init__(
        self,
        session_memory: SessionMemoryPort,
        conversation_repo: ConversationRepositoryPort,
    ) -> None:
        self._session_memory = session_memory
        self._conversation_repo = conversation_repo

    async def execute(
        self, command: CloseConversationCommand
    ) -> ConversationSession | None:
        session = await self._session_memory.get(command.chat_id)
        if session is None:
            return await self._conversation_repo.get_by_chat_id(command.chat_id)

        closed = session.model_copy(
            update={
                "status": "COMPLETED",
                "updated_at": datetime.now(timezone.utc),
            }
        )
        await self._conversation_repo.save(closed)
        await self._session_memory.delete(command.chat_id)
        return closed
