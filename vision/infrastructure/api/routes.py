from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status

from vision.application.commands.command import IngestImageCommand

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}

router = APIRouter(prefix="/vision", tags=["vision"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest_image(
    request: Request,
    chat_id: str = Form(...),
    user_message: str | None = Form(default=None),
    file: UploadFile = File(...),
) -> dict[str, str]:
    mime_type = file.content_type or ""
    if mime_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato no soportado: {mime_type}. Usa JPEG, PNG, WEBP o PDF.",
        )

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo está vacío.",
        )

    command = IngestImageCommand(
        chat_id=chat_id,
        image_bytes=image_bytes,
        mime_type=mime_type,
        user_message=user_message,
    )
    event = await request.app.state.ingest_use_case.execute(command)
    return {
        "status": "accepted",
        "event_id": event.event_id,
        "image_id": event.image_id,
    }
