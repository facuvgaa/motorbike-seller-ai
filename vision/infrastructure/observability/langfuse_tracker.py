from contextlib import contextmanager
import logging
from typing import Any, Iterator

from langfuse import Langfuse, propagate_attributes

logger = logging.getLogger(__name__)

MODEL_PRICING_PER_1M_USD: dict[str, tuple[float, float]] = {
    "qwen.qwen3-vl-235b-a22b-instruct": (0.53, 2.66),
    "qwen.qwen3-235b-a22b-2507": (0.22, 0.88),
}


def compute_cost_details(
    model: str,
    input_tokens: int,
    output_tokens: int,
) -> dict[str, float] | None:
    rates = MODEL_PRICING_PER_1M_USD.get(model)
    if rates is None:
        return None
    in_rate, out_rate = rates
    in_cost = round((input_tokens / 1_000_000) * in_rate, 8)
    out_cost = round((output_tokens / 1_000_000) * out_rate, 8)
    return {
        "input": in_cost,
        "output": out_cost,
        "total": round(in_cost + out_cost, 8),
    }


class _NoopObservation:
    def update(self, **kwargs: Any) -> None:
        return None


class VisionLangfuseTracker:
    def __init__(self) -> None:
        self._client: Langfuse | None = None

    def configure(
        self,
        public_key: str | None,
        secret_key: str | None,
        base_url: str = "https://cloud.langfuse.com",
        environment: str = "dev",
    ) -> bool:
        if not public_key or not secret_key:
            self._client = None
            logger.info("Langfuse desactivado en vision (sin LANGFUSE_PUBLIC_KEY/SECRET_KEY)")
            return False
        try:
            self._client = Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                base_url=base_url,
                environment=environment,
            )
            logger.info("Langfuse habilitado en vision (%s, env=%s)", base_url, environment)
            return True
        except Exception:
            logger.exception("No se pudo inicializar Langfuse en vision; continuando sin trazas")
            self._client = None
            return False

    def flush(self) -> None:
        if self._client is not None:
            try:
                self._client.flush()
            except Exception:
                logger.warning("Error haciendo flush a Langfuse en vision", exc_info=True)

    @contextmanager
    def trace_vision_job(
        self,
        chat_id: str,
        event_id: str,
        image_id: str,
        mime_type: str,
        user_message: str | None = None,
    ) -> Iterator[Any]:
        if self._client is None:
            yield _NoopObservation()
            return
        with self._client.start_as_current_observation(
            name="vision.process_document",
            as_type="span",
            input={
                "chat_id": chat_id,
                "event_id": event_id,
                "image_id": image_id,
                "mime_type": mime_type,
                "user_message": user_message,
            },
        ) as span:
            with propagate_attributes(
                session_id=chat_id,
                trace_name="vision.process_document",
                tags=["vision", "motobike", mime_type],
            ):
                yield span

    @contextmanager
    def observe_generation(
        self,
        model: str,
        metadata_input: dict[str, Any],
    ) -> Iterator[Any]:
        if self._client is None:
            yield _NoopObservation()
            return
        with self._client.start_as_current_observation(
            name="vision.bedrock_vlm_analyze",
            as_type="generation",
            model=model,
            model_parameters={"temperature": 0.0},
            input=metadata_input,
        ) as gen:
            yield gen

    @staticmethod
    def record_usage(
        observation: Any,
        model: str,
        output: Any,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        total_tokens: int | None = None,
    ) -> None:
        payload: dict[str, Any] = {"output": output}
        if prompt_tokens is not None and completion_tokens is not None:
            tot = total_tokens if total_tokens is not None else (prompt_tokens + completion_tokens)
            payload["usage_details"] = {
                "input": prompt_tokens,
                "output": completion_tokens,
                "total": tot,
            }
            costs = compute_cost_details(model, prompt_tokens, completion_tokens)
            if costs is not None:
                payload["cost_details"] = costs
        observation.update(**payload)


langfuse_tracker = VisionLangfuseTracker()
