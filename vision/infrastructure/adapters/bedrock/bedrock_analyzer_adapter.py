import asyncio
import base64

import pymupdf
from openai import AsyncOpenAI

from vision.domain.models.docs_model import VisionAnalysisResult
from vision.domain.ports.analyzer_port import VisionAnalyzerPort
from vision.domain.prompts.vision_prompt import build_vision_system_prompt
from vision.infrastructure.observability.langfuse_tracker import langfuse_tracker


class BedrockVisionAnalyzer(VisionAnalyzerPort):
    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self._model = model
        self._system_prompt = build_vision_system_prompt()

    async def analyze(
        self,
        image_bytes: bytes,
        mime_type: str,
        user_message: str | None = None,
    ) -> VisionAnalysisResult:
        image_parts = await self._build_image_parts(image_bytes, mime_type)
        user_text = (
            f"Mensaje del cliente: {user_message}"
            if user_message
            else "Analiza este archivo enviado por el cliente."
        )

        with langfuse_tracker.observe_generation(
            model=self._model,
            metadata_input={
                "mime_type": mime_type,
                "pages_sent": len(image_parts),
                "bytes_size": len(image_bytes),
                "user_message": user_text,
            },
        ) as gen:
            response = await self._client.chat.completions.create(
                model=self._model,
                temperature=0.0,
                messages=[
                    {"role": "system", "content": self._system_prompt},
                    {
                        "role": "user",
                        "content": [{"type": "text", "text": user_text}, *image_parts],
                    },
                ],
            )

            raw = response.choices[0].message.content or "{}"
            cleaned = self._strip_markdown_fences(raw)
            parsed = VisionAnalysisResult.model_validate_json(cleaned)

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

    async def _build_image_parts(
        self, data: bytes, mime_type: str
    ) -> list[dict]:
        if mime_type == "application/pdf":
            pages = await asyncio.to_thread(self._pdf_to_png_pages, data)
            if not pages:
                raise ValueError("El PDF no contiene páginas legibles.")
            return [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{base64.b64encode(p).decode('utf-8')}"
                    },
                }
                for p in pages
            ]

        encoded = base64.b64encode(data).decode("utf-8")
        return [
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{encoded}"},
            }
        ]

    @staticmethod
    def _pdf_to_png_pages(pdf_bytes: bytes, max_pages: int = 3) -> list[bytes]:
        pages: list[bytes] = []
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            for page in doc[:max_pages]:
                pix = page.get_pixmap(dpi=150)
                pages.append(pix.tobytes("png"))
        return pages

    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        return text.strip()