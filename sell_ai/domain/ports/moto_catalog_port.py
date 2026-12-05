from abc import ABC, abstractmethod
from typing import Any


class MotoCatalogPort(ABC):
    """Puerto hacia el catálogo, financiación y anuncios HITL (implementado vía MCP SSE con moto-ai)."""

    @abstractmethod
    async def search_motorbikes(
        self,
        brand: str | None = None,
        model: str | None = None,
        max_displacement_cc: int | None = None,
        max_price_ars: float | None = None,
        only_in_stock: bool = True,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def calculate_financing(
        self,
        motorbike_id: int,
        installments: int,
        financing_type: str | None = None,
        down_payment_ars: float | None = None,
        net_salary_ars: float | None = None,
        include_registration_in_financing: bool = False,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def create_sales_lead(
        self,
        idempotency_key: str,
        chat_id: str,
        motorbike_id: int,
        customer_accepted: bool,
        installments: int | None = None,
        financing_type: str | None = None,
        down_payment_ars: float | None = None,
        net_salary_ars: float | None = None,
        include_registration_in_financing: bool = False,
        customer_name: str | None = None,
        customer_contact: str | None = None,
        document_s3_url: str | None = None,
        observations: str | None = None,
    ) -> dict[str, Any]:
        ...
