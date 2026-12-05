import json

from openai import AsyncOpenAI

from hitl.domain.models.bitacora_model import AiSummary, BitacoraEntry
from hitl.domain.ports.chat_summarizer_port import ChatSummarizerPort
from hitl.domain.prompts.summary_prompt import build_bitacora_summary_prompt
from hitl.infrastructure.observability.langfuse_tracker import langfuse_tracker


class BedrockChatSummarizerAdapter(ChatSummarizerPort):
    """Genera un resumen ejecutivo estructurado (AiSummary) vía AWS Bedrock Mantle."""

    def __init__(self, base_url: str, api_key: str | None, model: str) -> None:
        self._api_key = api_key
        self._model = model
        self._client = (
            AsyncOpenAI(base_url=base_url, api_key=api_key) if api_key else None
        )
        self._system_prompt = build_bitacora_summary_prompt()

    async def summarize(self, entry: BitacoraEntry) -> AiSummary:
        if self._client is None:
            raise RuntimeError("BEDROCK_API_KEY no configurada para resumen IA")

        transcript = "\n".join(
            f"{m.role.upper()}: {m.content}" for m in entry.messages[-20:]
        ) or "(Sin mensajes registrados aún)"

        lead_snapshot = json.dumps(
            entry.model_dump(
                mode="json",
                exclude={"messages", "ai_summary", "document_presigned_url"},
            ),
            ensure_ascii=False,
        )

        messages = [
            {"role": "system", "content": self._system_prompt},
            {
                "role": "user",
                "content": (
                    f"Datos de la oportunidad:\n{lead_snapshot}\n\n"
                    f"Historial del chat:\n{transcript}"
                ),
            },
        ]

        with langfuse_tracker.trace_summary_generation(
            chat_id=entry.chat_id,
            lead_code=entry.code,
            model=self._model,
            messages=messages,
        ) as gen:
            response = await self._client.chat.completions.create(
                model=self._model,
                temperature=0.0,
                messages=messages,
            )

            raw = response.choices[0].message.content or "{}"
            cleaned = self._strip_markdown_fences(raw)
            parsed = AiSummary.model_validate_json(cleaned)

            usage = getattr(response, "usage", None)
            langfuse_tracker.record_usage(
                observation=gen,
                model=self._model,
                output=parsed.model_dump(mode="json"),
                prompt_tokens=getattr(usage, "prompt_tokens", None) if usage else None,
                completion_tokens=getattr(usage, "completion_tokens", None) if usage else None,
                total_tokens=getattr(usage, "total_tokens", None) if usage else None,
            )
            return parsed

    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        return text.strip()
