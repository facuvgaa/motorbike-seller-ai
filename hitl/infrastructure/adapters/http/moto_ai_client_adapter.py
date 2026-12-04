from typing import Any

import httpx

from hitl.domain.ports.lead_source_port import LeadSourcePort


class HttpMotoAiLeadAdapter(LeadSourcePort):
    """Adaptador HTTP async hacia la API REST de anuncios de venta de `moto-ai`."""

    def __init__(self, base_url: str, timeout_seconds: float = 10.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    async def list_leads(self, status: str | None = None) -> list[dict[str, Any]]:
        params = {"status": status} if status else None
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(f"{self._base_url}/api/sales-leads", params=params)
            resp.raise_for_status()
            return resp.json()

    async def get_lead(self, code: str) -> dict[str, Any] | None:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(f"{self._base_url}/api/sales-leads/{code}")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()

    async def review_lead(
        self,
        code: str,
        decision: str,
        reviewed_by: str,
        human_notes: str | None = None,
    ) -> dict[str, Any]:
        payload = {
            "decision": decision,
            "reviewedBy": reviewed_by,
            "humanNotes": human_notes,
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.patch(
                f"{self._base_url}/api/sales-leads/{code}/review",
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()
