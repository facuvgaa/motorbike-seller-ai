import logging
from typing import Any

import httpx

from hitl.domain.ports.conversation_source_port import ConversationSourcePort

logger = logging.getLogger(__name__)


class HttpSellAiConversationAdapter(ConversationSourcePort):
    """Adaptador HTTP async hacia `sell_ai` para leer el historial de chat guardado."""

    def __init__(self, base_url: str, timeout_seconds: float = 8.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    async def get_conversation(self, chat_id: str) -> dict[str, Any] | None:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(
                    f"{self._base_url}/sell/conversations/{chat_id}"
                )
                if resp.status_code == 404:
                    return None
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            logger.warning(
                "No se pudo recuperar conversación chat_id=%s desde sell_ai: %s",
                chat_id,
                exc,
            )
            return None
