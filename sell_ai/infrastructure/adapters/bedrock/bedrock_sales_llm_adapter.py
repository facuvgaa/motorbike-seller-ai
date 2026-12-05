import json
from typing import Any

from openai import AsyncOpenAI

from sell_ai.domain.models.chat_model import LlmStepResponse, LlmToolCall
from sell_ai.domain.ports.sales_llm_port import SalesLlmPort
from sell_ai.infrastructure.observability.langfuse_tracker import langfuse_tracker
from sell_ai.infrastructure.workflows.streaming import emit_token, has_stream_sink


class BedrockSalesLlmAdapter(SalesLlmPort):
    """Adaptador fino de AWS Bedrock Mantle: ejecuta UN paso ReAct (100% async, streaming SSE + Langfuse)."""

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self._model = model

    async def reason_step(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LlmStepResponse:
        if has_stream_sink():
            return await self._reason_step_streaming(messages, tools)

        with langfuse_tracker.observe_generation(
            name="sell_ai.bedrock_reason_step",
            model=self._model,
            messages=messages,
            temperature=0.2,
        ) as gen:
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

            step_res = LlmStepResponse(
                content=(msg.content or "").strip(),
                tool_calls=parsed_calls,
            )
            usage = getattr(response, "usage", None)
            langfuse_tracker.record_usage(
                observation=gen,
                model=self._model,
                output={
                    "content": step_res.content,
                    "tool_calls": [tc.model_dump() for tc in parsed_calls],
                },
                prompt_tokens=getattr(usage, "prompt_tokens", None) if usage else None,
                completion_tokens=getattr(usage, "completion_tokens", None) if usage else None,
                total_tokens=getattr(usage, "total_tokens", None) if usage else None,
            )
            return step_res

    async def _reason_step_streaming(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LlmStepResponse:
        with langfuse_tracker.observe_generation(
            name="sell_ai.bedrock_reason_step_stream",
            model=self._model,
            messages=messages,
            temperature=0.2,
        ) as gen:
            stream = await self._client.chat.completions.create(
                model=self._model,
                temperature=0.2,
                messages=messages,
                tools=tools,
                tool_choice="auto",
                stream=True,
                stream_options={"include_usage": True},
            )

            content_parts: list[str] = []
            tool_buffers: dict[int, dict[str, str]] = {}
            first_token_at = None
            prompt_tokens: int | None = None
            completion_tokens: int | None = None
            total_tokens: int | None = None

            async for chunk in stream:
                usage = getattr(chunk, "usage", None)
                if usage is not None:
                    prompt_tokens = getattr(usage, "prompt_tokens", prompt_tokens)
                    completion_tokens = getattr(usage, "completion_tokens", completion_tokens)
                    total_tokens = getattr(usage, "total_tokens", total_tokens)

                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta

                if delta.tool_calls:
                    for tc_delta in delta.tool_calls:
                        idx = tc_delta.index
                        buf = tool_buffers.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                        if tc_delta.id:
                            buf["id"] = tc_delta.id
                        if tc_delta.function:
                            if tc_delta.function.name:
                                buf["name"] += tc_delta.function.name
                            if tc_delta.function.arguments:
                                buf["arguments"] += tc_delta.function.arguments

                if delta.content:
                    if first_token_at is None:
                        first_token_at = langfuse_tracker.now_utc()
                    content_parts.append(delta.content)
                    if not tool_buffers:
                        await emit_token(delta.content)

            parsed_calls: list[LlmToolCall] = []
            for idx in sorted(tool_buffers):
                buf = tool_buffers[idx]
                raw_args = buf["arguments"] or "{}"
                try:
                    args = json.loads(raw_args)
                except json.JSONDecodeError:
                    args = {}
                parsed_calls.append(
                    LlmToolCall(
                        id=buf["id"] or f"call_{idx}",
                        name=buf["name"],
                        arguments=args,
                    )
                )

            step_res = LlmStepResponse(
                content="".join(content_parts).strip(),
                tool_calls=parsed_calls,
            )
            langfuse_tracker.record_usage(
                observation=gen,
                model=self._model,
                output={
                    "content": step_res.content,
                    "tool_calls": [tc.model_dump() for tc in parsed_calls],
                },
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                completion_start_time=first_token_at,
            )
            return step_res
