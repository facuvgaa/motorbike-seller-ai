from types import SimpleNamespace
from unittest.mock import AsyncMock

import pymupdf
from fastapi import FastAPI
from fastapi.testclient import TestClient

from vision.domain.models.docs_model import DocumentType
from vision.domain.models.vision_events import VisionRequestedEvent
from vision.infrastructure.adapters.bedrock.bedrock_analyzer_adapter import (
    BedrockVisionAnalyzer,
)
from vision.infrastructure.api.routes import router


def _make_sample_pdf(num_pages: int = 2) -> bytes:
    doc = pymupdf.open()
    for i in range(num_pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Recibo de sueldo pagina {i + 1}")
    return doc.tobytes()


def test_strip_markdown_fences():
    fenced = '```json\n{"doc_type": "MOTO"}\n```'
    assert BedrockVisionAnalyzer._strip_markdown_fences(fenced) == '{"doc_type": "MOTO"}'
    assert BedrockVisionAnalyzer._strip_markdown_fences('  {"a": 1}  ') == '{"a": 1}'


def test_pdf_to_png_pages_renders_and_caps_max_pages():
    pdf_bytes = _make_sample_pdf(num_pages=4)
    pages = BedrockVisionAnalyzer._pdf_to_png_pages(pdf_bytes, max_pages=2)

    assert len(pages) == 2
    for page_png in pages:
        assert page_png.startswith(b"\x89PNG")


async def test_bedrock_analyzer_parses_pdf_response_with_mocked_client():
    analyzer = BedrockVisionAnalyzer(
        base_url="https://example.invalid/v1",
        api_key="test-key",
        model="qwen.qwen3-vl-235b-a22b-instruct",
    )
    fake_json = (
        '```json\n'
        '{"doc_type": "BOLETA_SUELDO", "es_legible": true, "confidence": 0.95, '
        '"resumen": "Boleta válida.", "moto": null, '
        '"boleta_sueldo": {"empleador": "ACME", "sueldo_neto": 950000.0}, "dni": null}'
        '\n```'
    )
    fake_response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=fake_json))]
    )
    mock_create = AsyncMock(return_value=fake_response)
    analyzer._client.chat.completions.create = mock_create  # type: ignore[method-assign]

    result = await analyzer.analyze(
        image_bytes=_make_sample_pdf(num_pages=2),
        mime_type="application/pdf",
        user_message="mi boleta",
    )

    assert result.doc_type == DocumentType.BOLETA_SUELDO
    assert result.boleta_sueldo is not None
    assert result.boleta_sueldo.sueldo_neto == 950000.0
    sent_messages = mock_create.await_args.kwargs["messages"]
    user_parts = sent_messages[1]["content"]
    # 1 text part + 2 rendered PNG page parts
    assert len(user_parts) == 3
    assert user_parts[1]["image_url"]["url"].startswith("data:image/png;base64,")


def _build_test_client() -> tuple[TestClient, AsyncMock]:
    test_app = FastAPI()
    test_app.include_router(router)
    mock_use_case = AsyncMock()
    mock_use_case.execute.return_value = VisionRequestedEvent(
        event_id="evt-test-123",
        chat_id="chat-7",
        image_id="uploads/2026-12-02/doc.pdf",
        mime_type="application/pdf",
        user_message="consulta",
    )
    test_app.state.ingest_use_case = mock_use_case
    return TestClient(test_app), mock_use_case


def test_api_health():
    client, _ = _build_test_client()
    res = client.get("/vision/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_api_ingest_accepts_pdf():
    client, mock_use_case = _build_test_client()
    res = client.post(
        "/vision/ingest",
        data={"chat_id": "chat-7", "user_message": "consulta"},
        files={"file": ("recibo.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert res.status_code == 202
    assert res.json() == {
        "status": "accepted",
        "event_id": "evt-test-123",
        "image_id": "uploads/2026-12-02/doc.pdf",
    }
    mock_use_case.execute.assert_awaited_once()


def test_api_ingest_rejects_unsupported_mime_type():
    client, mock_use_case = _build_test_client()
    res = client.post(
        "/vision/ingest",
        data={"chat_id": "chat-7"},
        files={"file": ("notas.txt", b"hola", "text/plain")},
    )
    assert res.status_code == 400
    mock_use_case.execute.assert_not_awaited()


def test_api_ingest_rejects_empty_file():
    client, mock_use_case = _build_test_client()
    res = client.post(
        "/vision/ingest",
        data={"chat_id": "chat-7"},
        files={"file": ("vacio.png", b"", "image/png")},
    )
    assert res.status_code == 400
    mock_use_case.execute.assert_not_awaited()
