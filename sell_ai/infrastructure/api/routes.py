import asyncio
import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from sell_ai.application.commands.command import (
    CloseConversationCommand,
    HandleSalesTurnCommand,
)
from sell_ai.domain.models.chat_model import (
    ChatReply,
    ConversationSession,
    VisionContext,
)
from sell_ai.infrastructure.workflows.streaming import bind_stream_queue

router = APIRouter(prefix="/sell", tags=["sell-ai"])


class ChatTurnRequest(BaseModel):
    chat_id: str = Field(min_length=1)
    user_message: str = Field(min_length=1)
    vision_context: VisionContext | None = None


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/chat", response_model=ChatReply)
async def chat_turn(request: Request, body: ChatTurnRequest) -> ChatReply:
    command = HandleSalesTurnCommand(
        chat_id=body.chat_id,
        user_message=body.user_message,
        vision_context=body.vision_context,
        notify_async=False,
    )
    return await request.app.state.handle_turn_use_case.execute(command)


@router.post("/chat/stream")
async def chat_turn_stream(request: Request, body: ChatTurnRequest) -> StreamingResponse:
    """Ejecuta un turno de ventas emitiendo tokens en tiempo real (SSE)."""
    command = HandleSalesTurnCommand(
        chat_id=body.chat_id,
        user_message=body.user_message,
        vision_context=body.vision_context,
        notify_async=False,
    )
    use_case = request.app.state.handle_turn_use_case

    async def event_generator():
        queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()

        async def _run_turn() -> None:
            try:
                with bind_stream_queue(queue):
                    reply = await use_case.execute(command)
                await queue.put(("done", reply.model_dump(mode="json")))
            except Exception as exc:
                await queue.put(("error", {"error": str(exc)}))
            finally:
                await queue.put(None)

        task = asyncio.create_task(_run_turn())
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                event_name, payload = item
                data = json.dumps(payload, ensure_ascii=False)
                yield f"event: {event_name}\ndata: {data}\n\n"
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/chat/{chat_id}/close", response_model=ConversationSession)
async def close_conversation(request: Request, chat_id: str) -> ConversationSession:
    session = await request.app.state.close_conversation_use_case.execute(
        CloseConversationCommand(chat_id=chat_id)
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe conversación para chat_id={chat_id}",
        )
    return session


@router.get("/conversations", response_model=list[ConversationSession])
async def list_conversations(request: Request, limit: int = 50) -> list[ConversationSession]:
    return await request.app.state.conversation_repo.list_recent(limit=limit)


@router.get("/conversations/{chat_id}", response_model=ConversationSession)
async def get_conversation(request: Request, chat_id: str) -> ConversationSession:
    session = await request.app.state.conversation_repo.get_by_chat_id(chat_id)
    if session is None:
        session = await request.app.state.session_memory.get(chat_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe conversación para chat_id={chat_id}",
        )
    return session


@router.get("/chat/{chat_id}/stream")
async def stream_chat_replies(request: Request, chat_id: str) -> StreamingResponse:
    """Stream SSE para recibir `status`, `token` y `reply` asíncronos disparados por Kafka (`vision.results`)."""
    sse_hub = request.app.state.sse_hub

    async def event_generator():
        async for event_name, payload in sse_hub.subscribe(chat_id):
            data = json.dumps(payload, ensure_ascii=False)
            yield f"event: {event_name}\ndata: {data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
