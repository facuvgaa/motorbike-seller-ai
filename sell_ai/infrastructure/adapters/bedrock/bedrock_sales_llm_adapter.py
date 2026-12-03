import json
from typing import Any

from openai import AsyncOpenAI

from sell_ai.domain.models.chat_model import LlmStepResponse, LlmToolCall
from sell_ai.domain.ports.sales_llm_port import SalesLlmPort


class BedrockSalesLlmAdapter(SalesLlmPort):
    """Adaptador fino de AWS Bedrock Mantle: ejecuta UN paso ReAct (100% async)."""

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self._model = model

    async def reason_step(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LlmStepResponse:
        response = await self._client.chat.completions.create(
            model=self._model,
            temperature=0.2,
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
        msg = response.choices[0].message
        parsed_calls: list[LlmToolCall] = []

        for tc in msg.tool_calls or []:
            raw_args = tc.function.arguments or "{}"
            try:
                args = json.loads(raw_args)
            except json.JSONDecodeError:
                args = {}
            parsed_calls.append(
                LlmToolCall(id=tc.id, name=tc.function.name, arguments=args)
            )

        return LlmStepResponse(
            content=(msg.content or "").strip(),
            tool_calls=parsed_calls,
        )
