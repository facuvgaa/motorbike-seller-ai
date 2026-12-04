from abc import ABC, abstractmethod
from typing import Any


class LeadSourcePort(ABC):
    """Puerto para leer y resolver anuncios de venta (implementado contra moto-ai REST)."""

    @abstractmethod
    async def list_leads(self, status: str | None = None) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def get_lead(self, code: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def review_lead(
        self,
        code: str,
        decision: str,
        reviewed_by: str,
        human_notes: str | None = None,
    ) -> dict[str, Any]:
        ...
