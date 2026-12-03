import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sell_ai.application.commands.command import (
    CloseConversationCommand,
    HandleSalesTurnCommand,
)
from sell_ai.application.use_case.close_conversation import CloseConversationUseCase
from sell_ai.application.use_case.handle_sales_turn import HandleSalesTurnUseCase
from sell_ai.domain.models.chat_model import (
    ChatReply,
    ConversationSession,
    LlmStepResponse,
    LlmToolCall,
    VisionContext,
)
from sell_ai.domain.ports.chat_notifier_port import ChatNotifierPort
from sell_ai.domain.ports.conversation_repository_port import ConversationRepositoryPort
from sell_ai.domain.ports.moto_catalog_port import MotoCatalogPort
from sell_ai.domain.ports.sales_llm_port import SalesLlmPort
from sell_ai.domain.ports.session_memory_port import SessionMemoryPort
from sell_ai.infrastructure.adapters.bedrock.bedrock_sales_llm_adapter import (
    BedrockSalesLlmAdapter,
)
from sell_ai.infrastructure.adapters.kafka.kafka_vision_consumer import (
    KafkaVisionResultsConsumer,
)
from sell_ai.infrastructure.adapters.postgres.postgres_conversation_repository_adapter import (
    PostgresConversationRepositoryAdapter,
)
from sell_ai.infrastructure.api.routes import router
from sell_ai.infrastructure.workflows.langgraph_sales_workflow_adapter import (
    LangGraphSalesWorkflowAdapter,
)


class FakeSessionMemory(SessionMemoryPort):
    def __init__(self) -> None:
        self.store: dict[str, ConversationSession] = {}

    async def get(self, chat_id: str) -> ConversationSession | None:
        return self.store.get(chat_id)

    async def save(self, session: ConversationSession) -> None:
        self.store[session.chat_id] = session

    async def delete(self, chat_id: str) -> None:
        self.store.pop(chat_id, None)


class FakeConversationRepo(ConversationRepositoryPort):
    def __init__(self) -> None:
        self.store: dict[str, ConversationSession] = {}

    async def save(self, session: ConversationSession) -> None:
        self.store[session.chat_id] = session

    async def get_by_chat_id(self, chat_id: str) -> ConversationSession | None:
        return self.store.get(chat_id)

    async def list_recent(self, limit: int = 50) -> list[ConversationSession]:
        return list(self.store.values())[:limit]


class FakeNotifier(ChatNotifierPort):
    def __init__(self) -> None:
        self.sent: list[ChatReply] = []

    async def notify(self, reply: ChatReply) -> None:
        self.sent.append(reply)


class FakeCatalog(MotoCatalogPort):
    def __init__(self) -> None:
        self.created_leads: list[dict] = []

    async def search_motorbikes(self, **kwargs):
        return [{"id": 1, "brand": "Honda", "model": "Wave 110S", "priceArs": 2950000.0, "stock": 5}]

    async def calculate_financing(self, **kwargs):
        return {"motorbikeId": 1, "monthlyInstallmentArs": 236085.9, "eligibility": "APPROVED"}

    async def create_sales_lead(self, **kwargs):
        self.created_leads.append(kwargs)
        return {"code": "VTA-2026-ABC123", "status": "PENDING_HUMAN_REVIEW"}


class SequenceFakeLlm(SalesLlmPort):
    def __init__(self, responses: list[LlmStepResponse]) -> None:
        self._responses = list(responses)
        self.call_count = 0

    async def reason_step(self, messages, tools) -> LlmStepResponse:
        self.call_count += 1
        return self._responses.pop(0)


async def test_guardrail_unreadable_image_skips_llm_and_mcp():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    notifier = FakeNotifier()
    llm = SequenceFakeLlm([LlmStepResponse(content="NO DEBERIA LLAMARSE")])
    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=FakeCatalog())
    uc = HandleSalesTurnUseCase(memory, repo, workflow, notifier)

    reply = await uc.execute(
        HandleSalesTurnCommand(
            chat_id="chat-blurry",
            user_message="te mando mi recibo",
            vision_context=VisionContext(
                event_id="evt-1",
                image_id="uploads/2026-12-03/borrosa.png",
                doc_type="NO_LEGIBLE",
                es_legible=False,
                confidence=0.1,
                resumen="Imagen borrosa.",
            ),
            notify_async=True,
        )
    )

    assert llm.call_count == 0
    assert "poco legible" in reply.reply.lower()
    assert "chat-blurry" in memory.store
    assert "chat-blurry" not in repo.store
    assert len(notifier.sent) == 1


async def test_guardrail_blocks_create_sales_lead_when_name_and_dni_are_missing():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    catalog = FakeCatalog()
    # El LLM intenta reservar directamente SIN nombre ni DNI
    llm = SequenceFakeLlm(
        [
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="call-lead-1",
                        name="create_sales_lead",
                        arguments={
                            "idempotencyKey": "chat-no-id-1-12",
                            "chatId": "chat-no-id",
                            "motorbikeId": 1,
                            "installments": 12,
                            "customerAccepted": True,
                        },
                    )
                ]
            )
        ]
    )
    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=catalog)
    uc = HandleSalesTurnUseCase(memory, repo, workflow, FakeNotifier())

    reply = await uc.execute(
        HandleSalesTurnCommand(
            chat_id="chat-no-id",
            user_message="si dale, reservame la Wave en 12 cuotas!",
        )
    )

    # Guardrail determinista: NO llamó a moto-ai ni cerró la charla
    assert len(catalog.created_leads) == 0
    assert reply.sales_lead_code is None
    assert reply.conversation_completed is False
    assert "nombre completo" in reply.reply.lower()
    assert "dni" in reply.reply.lower()
    assert "chat-no-id" in memory.store
    assert "chat-no-id" not in repo.store


async def test_guardrail_blocks_when_only_dni_is_missing():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    catalog = FakeCatalog()
    await memory.save(ConversationSession(chat_id="chat-only-name", customer_name="Martín Fernández"))

    llm = SequenceFakeLlm(
        [
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="call-lead-2",
                        name="create_sales_lead",
                        arguments={
                            "idempotencyKey": "chat-only-name-1-12",
                            "chatId": "chat-only-name",
                            "motorbikeId": 1,
                            "customerAccepted": True,
                        },
                    )
                ]
            )
        ]
    )
    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=catalog)
    uc = HandleSalesTurnUseCase(memory, repo, workflow, FakeNotifier())

    reply = await uc.execute(
        HandleSalesTurnCommand(
            chat_id="chat-only-name",
            user_message="confirmo la reserva",
        )
    )

    assert len(catalog.created_leads) == 0
    assert "dni" in reply.reply.lower()
    assert "nombre completo" not in reply.reply.lower()


async def test_react_cycle_with_valid_identity_creates_lead_and_archives_to_postgres():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    catalog = FakeCatalog()
    llm = SequenceFakeLlm(
        [
            # Ronda 1: LLM decide llamar create_sales_lead
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="call-lead-ok",
                        name="create_sales_lead",
                        arguments={
                            "idempotencyKey": "chat-ok-1-12",
                            "chatId": "chat-ok",
                            "motorbikeId": 1,
                            "installments": 12,
                            "customerAccepted": True,
                            "observations": "Aceptó 12 cuotas",
                        },
                    )
                ]
            ),
            # Ronda 2 (tras mcp_tools_node): LLM responde al cliente con el código
            LlmStepResponse(
                content="¡Listo Martín! Generé tu reserva VTA-2026-ABC123 para revisión de un asesor."
            ),
        ]
    )
    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=catalog)
    uc = HandleSalesTurnUseCase(memory, repo, workflow, FakeNotifier())

    reply = await uc.execute(
        HandleSalesTurnCommand(
            chat_id="chat-ok",
            user_message="te mando mi DNI, confirmo la Wave",
            vision_context=VisionContext(
                event_id="evt-dni",
                image_id="uploads/2026-12-03/dni.jpg",
                doc_type="DNI",
                es_legible=True,
                confidence=0.99,
                resumen="DNI frente de Martín Fernández.",
                customer_name="Martín Fernández",
                customer_dni="38456789",
            ),
        )
    )

    assert llm.call_count == 2
    assert len(catalog.created_leads) == 1
    assert catalog.created_leads[0]["customer_name"] == "Martín Fernández"
    assert "DNI: 38456789" in catalog.created_leads[0]["observations"]
    assert reply.sales_lead_code == "VTA-2026-ABC123"
    assert reply.conversation_completed is True
    # Archivada en Postgres y limpiada de Redis
    assert "chat-ok" not in memory.store
    assert "chat-ok" in repo.store
    saved = repo.store["chat-ok"]
    assert saved.customer_name == "Martín Fernández"
    assert saved.customer_dni == "38456789"
    assert saved.status == "COMPLETED"


async def test_close_conversation_use_case_persists_active_redis_session():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    await memory.save(
        ConversationSession(
            chat_id="chat-manual",
            customer_name="Ana López",
            customer_dni="40123456",
            net_salary_ars=950000.0,
        )
    )

    uc = CloseConversationUseCase(memory, repo)
    closed = await uc.execute(CloseConversationCommand(chat_id="chat-manual"))

    assert closed is not None
    assert closed.status == "COMPLETED"
    assert "chat-manual" not in memory.store
    assert "chat-manual" in repo.store


async def test_postgres_conversation_repo_roundtrip_with_sqlite():
    repo = PostgresConversationRepositoryAdapter("sqlite:///:memory:")
    session = ConversationSession(
        chat_id="chat-sql",
        customer_name="Martín Fernández",
        customer_dni="38456789",
        net_salary_ars=1727750.99,
        document_s3_url="s3://motobike-vision/uploads/boleta.pdf",
        sales_lead_code="VTA-2026-XYZ",
        status="COMPLETED",
    )
    await repo.save(session)

    loaded = await repo.get_by_chat_id("chat-sql")
    assert loaded is not None
    assert loaded.customer_name == "Martín Fernández"
    assert loaded.customer_dni == "38456789"
    assert loaded.sales_lead_code == "VTA-2026-XYZ"


async def test_bedrock_adapter_reason_step_parses_tool_calls():
    adapter = BedrockSalesLlmAdapter(
        base_url="https://example.invalid/v1",
        api_key="test-key",
        model="qwen.qwen3-235b-a22b-2507",
    )
    tool_call = SimpleNamespace(
        id="call-1",
        function=SimpleNamespace(
            name="search_motorbikes",
            arguments=json.dumps({"brand": "Honda"}),
        ),
    )
    fake_resp = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[tool_call]))]
    )
    adapter._client.chat.completions.create = AsyncMock(return_value=fake_resp)  # type: ignore[method-assign]

    step = await adapter.reason_step(messages=[{"role": "user", "content": "hola"}], tools=[])
    assert len(step.tool_calls) == 1
    assert step.tool_calls[0].name == "search_motorbikes"
    assert step.tool_calls[0].arguments == {"brand": "Honda"}


def test_kafka_vision_consumer_parses_dni_event():
    raw = json.dumps(
        {
            "event_id": "evt-dni-1",
            "chat_id": "chat-42",
            "image_id": "uploads/2026-12-03/dni.jpg",
            "user_message": "aca va mi dni",
            "status": "OK",
            "analysis": {
                "doc_type": "DNI",
                "es_legible": True,
                "confidence": 0.99,
                "resumen": "DNI frente legible.",
                "dni": {"nombre_completo": "Martín Fernández", "numero_documento": "38.456.789"},
            },
        }
    ).encode("utf-8")

    cmd = KafkaVisionResultsConsumer.parse_vision_event(raw)
    assert cmd is not None
    assert cmd.vision_context is not None
    assert cmd.vision_context.customer_name == "Martín Fernández"
    assert cmd.vision_context.customer_dni == "38.456.789"


def test_fastapi_routes_health_and_chat():
    app = FastAPI()
    app.include_router(router)
    mock_uc = AsyncMock()
    mock_uc.execute.return_value = ChatReply(
        chat_id="chat-7",
        reply="Tenemos Honda Wave 110S a $2.950.000.",
    )
    app.state.handle_turn_use_case = mock_uc
    client = TestClient(app)

    assert client.get("/sell/health").json() == {"status": "ok"}
    resp = client.post(
        "/sell/chat",
        json={"chat_id": "chat-7", "user_message": "hola que Honda tienen?"},
    )
    assert resp.status_code == 200
    assert resp.json()["chat_id"] == "chat-7"
