import asyncio
import json
from typing import Any
from urllib.parse import urljoin

import httpx

from sell_ai.domain.ports.moto_catalog_port import MotoCatalogPort


class McpMotoCatalogAdapter(MotoCatalogPort):
    """Cliente MCP sobre SSE hacia `moto-ai` (Spring AI MCP Server)."""

    def __init__(self, sse_url: str, timeout_seconds: float = 15.0) -> None:
        self._sse_url = sse_url
        self._timeout = timeout_seconds

    async def _call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        # Filtra None para no enviar parámetros opcionales vacíos
        clean_args = {k: v for k, v in arguments.items() if v is not None}

        endpoint_ready = asyncio.Event()
        post_url: str | None = None
        responses: dict[int, dict[str, Any]] = {}
        waiters: dict[int, asyncio.Event] = {}

        async with httpx.AsyncClient(timeout=None) as client:
            async def sse_reader() -> None:
                nonlocal post_url
                async with client.stream(
                    "GET",
                    self._sse_url,
                    headers={"Accept": "text/event-stream"},
                ) as resp:
                    resp.raise_for_status()
                    event_type: str | None = None
                    async for line in resp.aiter_lines():
                        if line.startswith("event:"):
                            event_type = line.split(":", 1)[1].strip()
                        elif line.startswith("data:"):
                            data = line.split(":", 1)[1].strip()
                            if event_type == "endpoint" and data:
                                post_url = urljoin(self._sse_url, data)
                                endpoint_ready.set()
                            elif event_type == "message" and data:
                                msg = json.loads(data)
                                req_id = msg.get("id")
                                if req_id is not None:
                                    responses[req_id] = msg
                                    if req_id in waiters:
                                        waiters[req_id].set()

            reader_task = asyncio.create_task(sse_reader())
            try:
                await asyncio.wait_for(endpoint_ready.wait(), timeout=self._timeout)
                assert post_url is not None

                async def rpc(req_id: int, method: str, params: dict[str, Any]) -> dict[str, Any]:
                    waiters[req_id] = asyncio.Event()
                    resp = await client.post(
                        post_url,
                        json={
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "method": method,
                            "params": params,
                        },
                    )
                    resp.raise_for_status()
                    await asyncio.wait_for(waiters[req_id].wait(), timeout=self._timeout)
                    return responses[req_id]

                await rpc(
                    1,
                    "initialize",
                    {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "sell-ai-mcp-client", "version": "1.0.0"},
                    },
                )
                await client.post(
                    post_url,
                    json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                )

                tool_resp = await rpc(
                    2,
                    "tools/call",
                    {"name": name, "arguments": clean_args},
                )
                if "error" in tool_resp:
                    raise RuntimeError(f"MCP error en {name}: {tool_resp['error']}")

                result = tool_resp.get("result", {})
                content = result.get("content", [])
                text = content[0].get("text", "{}") if content else "{}"
                if result.get("isError"):
                    raise RuntimeError(f"Tool {name} devolvió error: {text}")
                return json.loads(text)
            finally:
                reader_task.cancel()
                try:
                    await reader_task
                except asyncio.CancelledError:
                    pass

    async def search_motorbikes(
        self,
        brand: str | None = None,
        model: str | None = None,
        max_displacement_cc: int | None = None,
        max_price_ars: float | None = None,
        only_in_stock: bool = True,
    ) -> list[dict[str, Any]]:
        return await self._call_tool(
            "search_motorbikes",
            {
                "brand": brand,
                "model": model,
                "maxDisplacementCc": max_displacement_cc,
                "maxPriceArs": max_price_ars,
                "onlyInStock": only_in_stock,
            },
        )

    async def calculate_financing(
        self,
        motorbike_id: int,
        installments: int,
        financing_type: str | None = None,
        down_payment_ars: float | None = None,
        net_salary_ars: float | None = None,
        include_registration_in_financing: bool = False,
    ) -> dict[str, Any]:
        return await self._call_tool(
            "calculate_financing",
            {
                "motorbikeId": motorbike_id,
                "installments": installments,
                "financingType": financing_type,
                "downPaymentArs": down_payment_ars,
                "netSalaryArs": net_salary_ars,
                "includeRegistrationInFinancing": include_registration_in_financing,
            },
        )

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
        return await self._call_tool(
            "create_sales_lead",
            {
                "idempotencyKey": idempotency_key,
                "chatId": chat_id,
                "motorbikeId": motorbike_id,
                "installments": installments,
                "financingType": financing_type,
                "downPaymentArs": down_payment_ars,
                "netSalaryArs": net_salary_ars,
                "includeRegistrationInFinancing": include_registration_in_financing,
                "customerAccepted": customer_accepted,
                "customerName": customer_name,
                "customerContact": customer_contact,
                "documentS3Url": document_s3_url,
                "observations": observations,
            },
        )
