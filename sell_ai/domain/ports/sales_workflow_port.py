from abc import ABC, abstractmethod

from sell_ai.domain.models.chat_model import (
    ChatReply,
    ConversationSession,
    VisionContext,
)


class SalesWorkflowPort(ABC):
    """Puerto del motor de flujo conversacional (implementado con LangGraph)."""

    @abstractmethod
    async def run_turn(
        self,
        session: ConversationSession,
        user_message: str | None,
        vision_context: VisionContext | None = None,
    ) -> tuple[ConversationSession, ChatReply]:
        ...
