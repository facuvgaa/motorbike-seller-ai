from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from hitl.application.commands.command import ReviewBitacoraEntryCommand
from hitl.application.use_case.get_bitacora_detail import GetBitacoraDetailUseCase
from hitl.application.use_case.list_bitacora_entries import ListBitacoraEntriesUseCase
from hitl.application.use_case.review_bitacora_entry import ReviewBitacoraEntryUseCase
from hitl.domain.models.bitacora_model import AiSummary, BitacoraEntry
from hitl.domain.ports.chat_summarizer_port import ChatSummarizerPort
from hitl.domain.ports.conversation_source_port import ConversationSourcePort
from hitl.domain.ports.lead_source_port import LeadSourcePort
from hitl.domain.ports.presigned_url_port import PresignedUrlPort
from hitl.infrastructure.adapters.bedrock.bedrock_summarizer_adapter import (
    BedrockChatSummarizerAdapter,
)
from hitl.infrastructure.adapters.minio.s3_presigned_url_adapter import (
    S3PresignedUrlAdapter,
)
from hitl.infrastructure.api.routes import router

SAMPLE_LEAD = {
    "code": "VTA-2026-C73AE0",
    "status": "PENDING_HUMAN_REVIEW",
    "chatId": "chat-42",
    "motorbikeId": 1,
    "motorbikeLabel": "Honda Wave 110S (2026)",
    "financingPlanName": "Plan 12 cuotas fijas",
    "installments": 12,
    "listPriceArs": 2950000.0,
    "registrationTotalArs": 286750.0,
    "onRoadPriceArs": 3236750.0,
    "includeRegistrationInFinancing": False,
    "downPaymentArs": 600000.0,
    "totalCashUpfrontArs": 886750.0,
    "monthlyInstallmentArs": 236085.9,
    "netSalaryArs": 1727750.99,
    "customerAccepted": True,
    "stockReserved": True,
    "customerName": "Martín Fernández",
    "customerContact": "+5491155551234",
    "documentS3Url": "s3://motobike-vision/uploads/2026-12-02/boleta.pdf",
    "observations": "DNI: 38456789. Boleta verificada por vision.",
}

SAMPLE_CONVERSATION = {
    "chat_id": "chat-42",
    "customer_name": "Martín Fernández",
    "customer_dni": "38456789",
    "net_salary_ars": 1727750.99,
    "document_s3_url": "s3://motobike-vision/uploads/2026-12-02/boleta.pdf",
    "messages": [
        {"role": "user", "content": "Hola, quiero la Honda Wave en 12 cuotas"},
        {"role": "assistant", "content": "Perfecto, te paso la cotización puesta en calle..."},
    ],
}


class FakeLeadSource(LeadSourcePort):
    def __init__(self) -> None:
        self.leads = {SAMPLE_LEAD["code"]: dict(SAMPLE_LEAD)}

    async def list_leads(self, status: str | None = None):
        items = list(self.leads.values())
        return [l for l in items if status is None or l["status"] == status]

    async def get_lead(self, code: str):
        return self.leads.get(code)

    async def review_lead(self, code: str, decision: str, reviewed_by: str, human_notes: str | None = None):
        lead = dict(self.leads[code])
        lead["status"] = "APPROVED_BY_HUMAN" if decision == "APPROVE" else "REJECTED_BY_HUMAN"
        lead["reviewedBy"] = reviewed_by
        lead["humanNotes"] = human_notes
        lead["stockReserved"] = decision == "APPROVE"
        self.leads[code] = lead
        return lead


class FakeConversationSource(ConversationSourcePort):
    async def get_conversation(self, chat_id: str):
        return SAMPLE_CONVERSATION if chat_id == "chat-42" else None


class FakePresigner(PresignedUrlPort):
    async def generate_url(self, s3_url_or_key: str, expires_in_seconds: int = 600):
        return f"http://localhost:9000/signed/{s3_url_or_key}?exp={expires_in_seconds}"


class FakeSummarizer(ChatSummarizerPort):
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    async def summarize(self, entry: BitacoraEntry) -> AiSummary:
        self.calls += 1
        if self.fail:
            raise RuntimeError("Bedrock offline")
        return AiSummary(
            headline="Martín Fernández solicita Honda Wave 110S en 12 cuotas",
            bullet_points=["Sueldo neto verificado: $1.727.750,99 ARS", "Cuota: $236.085,90 ARS"],
            risk_flags=[],
            recommended_action="APPROVE",
        )


async def test_list_bitacora_entries_signs_presigned_urls():
    uc = ListBitacoraEntriesUseCase(FakeLeadSource(), FakePresigner())
    entries = await uc.execute(status="PENDING_HUMAN_REVIEW")

    assert len(entries) == 1
    assert entries[0].code == "VTA-2026-C73AE0"
    assert entries[0].customer_dni == "38456789"
    assert entries[0].document_presigned_url is not None
    assert "signed" in entries[0].document_presigned_url


async def test_get_bitacora_detail_combines_lead_chat_s3_and_caches_ai_summary():
    summarizer = FakeSummarizer()
    uc = GetBitacoraDetailUseCase(
        FakeLeadSource(),
        FakeConversationSource(),
        FakePresigner(),
        summarizer,
    )

    first = await uc.execute("VTA-2026-C73AE0", include_ai_summary=True)
    second = await uc.execute("VTA-2026-C73AE0", include_ai_summary=True)

    assert first is not None and second is not None
    assert len(first.messages) == 2
    assert first.ai_summary is not None
    assert first.ai_summary.recommended_action == "APPROVE"
    assert first.document_presigned_url is not None
    # Segunda lectura reutiliza el resumen cacheado sin volver a llamar a Bedrock
    assert summarizer.calls == 1


async def test_get_bitacora_detail_falls_back_gracefully_when_ai_fails():
    uc = GetBitacoraDetailUseCase(
        FakeLeadSource(),
        FakeConversationSource(),
        FakePresigner(),
        FakeSummarizer(fail=True),
    )

    entry = await uc.execute("VTA-2026-C73AE0", include_ai_summary=True)
    assert entry is not None
    assert entry.ai_summary is not None
    assert "Honda Wave 110S" in entry.ai_summary.headline
    assert entry.ai_summary.recommended_action == "APPROVE"


async def test_review_bitacora_entry_updates_status():
    uc = ReviewBitacoraEntryUseCase(FakeLeadSource(), FakePresigner())
    updated = await uc.execute(
        ReviewBitacoraEntryCommand(
            code="VTA-2026-C73AE0",
            decision="APPROVE",
            reviewed_by="vendedor.facu",
            human_notes="Boleta verificada en S3, todo ok",
        )
    )
    assert updated.status == "APPROVED_BY_HUMAN"
    assert updated.reviewed_by == "vendedor.facu"


async def test_s3_presigned_url_adapter_parses_and_signs_minio_url():
    adapter = S3PresignedUrlAdapter(
        default_bucket="motobike-vision",
        region="us-east-1",
        endpoint_url="http://localhost:9000",
        access_key="minioadmin",
        secret_key="minioadmin123",
    )
    assert adapter.parse_bucket_and_key("s3://motobike-vision/uploads/a.pdf") == (
        "motobike-vision",
        "uploads/a.pdf",
    )
    assert adapter.parse_bucket_and_key("uploads/b.png") == (
        "motobike-vision",
        "uploads/b.png",
    )

    url = await adapter.generate_url("s3://motobike-vision/uploads/a.pdf", expires_in_seconds=300)
    assert url is not None
    assert url.startswith("http://localhost:9000/motobike-vision/uploads/a.pdf?")
    assert "X-Amz-Signature=" in url


async def test_s3_presigned_url_adapter_uses_regional_aws_endpoint_by_default():
    adapter = S3PresignedUrlAdapter(
        default_bucket="motobike-prod-vision-docs",
        region="us-east-2",
        endpoint_url=None,
        access_key="AKIAFAKEKEY",
        secret_key="FAKESECRETKEY",
    )
    url = await adapter.generate_url("s3://motobike-prod-vision-docs/uploads/a.pdf", expires_in_seconds=300)
    assert url is not None
    assert url.startswith("https://s3.us-east-2.amazonaws.com/motobike-prod-vision-docs/uploads/a.pdf?")
    assert "us-east-2" in url
    assert "X-Amz-Signature=" in url


async def test_bedrock_summarizer_parses_fenced_json():
    adapter = BedrockChatSummarizerAdapter(
        base_url="https://example.invalid/v1",
        api_key="test-key",
        model="qwen.qwen3-235b-a22b-2507",
    )
    fake_json = (
        '```json\n'
        '{"headline":"Martín quiere Wave 110S","bullet_points":["Cuota aprobable"],'
        '"risk_flags":[],"recommended_action":"APPROVE"}'
        '\n```'
    )
    fake_resp = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=fake_json))]
    )
    adapter._client.chat.completions.create = AsyncMock(return_value=fake_resp)  # type: ignore[union-attr]

    entry = BitacoraEntry(
        code="VTA-1",
        status="PENDING_HUMAN_REVIEW",
        chat_id="chat-42",
        motorbike_id=1,
        motorbike_label="Honda Wave 110S",
    )
    summary = await adapter.summarize(entry)
    assert summary.recommended_action == "APPROVE"
    assert summary.headline == "Martín quiere Wave 110S"


def test_hitl_fastapi_routes():
    app = FastAPI()
    app.include_router(router)
    app.state.list_entries_use_case = ListBitacoraEntriesUseCase(FakeLeadSource(), FakePresigner())
    app.state.get_detail_use_case = GetBitacoraDetailUseCase(
        FakeLeadSource(), FakeConversationSource(), FakePresigner(), FakeSummarizer()
    )
    app.state.review_entry_use_case = ReviewBitacoraEntryUseCase(FakeLeadSource(), FakePresigner())
    client = TestClient(app)

    assert client.get("/hitl/health").json() == {"status": "ok"}
    assert len(client.get("/hitl/entries").json()) == 1
    detail = client.get("/hitl/entries/VTA-2026-C73AE0").json()
    assert detail["ai_summary"]["recommended_action"] == "APPROVE"
    assert len(detail["messages"]) == 2
    assert client.get("/hitl/entries/NO-EXISTE").status_code == 404
