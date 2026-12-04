from abc import ABC, abstractmethod

from hitl.domain.models.bitacora_model import AiSummary, BitacoraEntry


class ChatSummarizerPort(ABC):
    """Puerto para generar el resumen ejecutivo por IA de una ficha de bitácora."""

    @abstractmethod
    async def summarize(self, entry: BitacoraEntry) -> AiSummary:
        ...
