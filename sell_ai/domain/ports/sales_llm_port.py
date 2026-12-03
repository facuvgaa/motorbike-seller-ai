from abc import ABC, abstractmethod
from typing import Any

from sell_ai.domain.models.chat_model import LlmStepResponse


class SalesLlmPort(ABC):
    """Puerto hacia el modelo LLM vendedor (un solo paso de razonamiento ReAct, 100% async)."""

    @abstractmethod
    async def reason_step(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LlmStepResponse:
        """Ejecuta una única llamada al LLM y devuelve texto o tool_calls."""
        ...
