from asyncio import Queue
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator

_STREAM_QUEUE: ContextVar[Queue[tuple[str, dict[str, Any]] | None] | None] = ContextVar(
    "sell_ai_stream_queue",
    default=None,
)


def has_stream_sink() -> bool:
    return _STREAM_QUEUE.get() is not None


async def emit_token(delta: str) -> None:
    queue = _STREAM_QUEUE.get()
    if queue is not None and delta:
        await queue.put(("token", {"delta": delta}))


async def emit_status(text: str) -> None:
    queue = _STREAM_QUEUE.get()
    if queue is not None and text:
        await queue.put(("status", {"text": text}))


@contextmanager
def bind_stream_queue(
    queue: Queue[tuple[str, dict[str, Any]] | None],
) -> Iterator[None]:
    token = _STREAM_QUEUE.set(queue)
    try:
        yield
    finally:
        _STREAM_QUEUE.reset(token)
