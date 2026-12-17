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
        return [
            {
                "id": 1,
                "brand": "Honda",
                "model": "Wave 110S",
                "displacementCc": 110,
                "year": 2026,
                "category": "CUB",
                "priceArs": 2950000.0,
                "stock": 5,
            },
            {
                "id": 2,
                "brand": "Honda",
                "model": "CB 125F Twister",
                "displacementCc": 125,
                "year": 2026,
                "category": "STREET",
                "priceArs": 4100000.0,
                "stock": 4,
            },
        ]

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
                            "customerContact": "+5491155551234",
                            "observations": "Aceptó 12 cuotas",
                        },
                    )
                ]
            ),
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
                resumen="DNI + boleta de sueldo de Martín Fernández.",
                net_salary_ars=1727750.99,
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


async def test_deal_draft_persists_quote_across_turns_and_injects_into_prompt():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    notifier = FakeNotifier()

    class RichFakeCatalog(FakeCatalog):
        async def calculate_financing(self, **kwargs):
            return {
                "motorbikeId": 1,
                "motorbikeLabel": "Honda Wave 110S (2026)",
                "listPriceArs": 2950000.0,
                "financingType": "AGENCY_FINANCING",
                "installments": 6,
                "downPaymentArs": 590000.0,
                "includeRegistrationInFinancing": False,
                "monthlyInstallmentArs": 421500.0,
                "onRoadPriceArs": 3236750.0,
                "totalCashUpfrontArs": 876750.0,
                "eligibility": "SALARY_NOT_PROVIDED",
            }

    captured_system_prompts: list[str] = []

    class CapturingLlm(SalesLlmPort):
        def __init__(self, responses: list[LlmStepResponse]) -> None:
            self._responses = list(responses)

        async def reason_step(self, messages, tools) -> LlmStepResponse:
            captured_system_prompts.append(messages[0]["content"])
            return self._responses.pop(0)

    llm = CapturingLlm(
        [
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-calc",
                        name="calculate_financing",
                        arguments={
                            "motorbikeId": 1,
                            "installments": 6,
                            "financingType": "AGENCY_FINANCING",
                            "downPaymentArs": 590000,
                        },
                    )
                ]
            ),
            LlmStepResponse(content="En 6 cuotas te queda $421.500/mes."),
            LlmStepResponse(content="Perfecto, cerramos!"),
        ]
    )
    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=RichFakeCatalog())
    uc = HandleSalesTurnUseCase(memory, repo, workflow, notifier)

    await uc.execute(HandleSalesTurnCommand(chat_id="chat-deal", user_message="cotizame la wave en 6"))
    saved = await memory.get("chat-deal")
    assert saved is not None
    assert saved.deal.motorbike_id == 1
    assert saved.deal.installments == 6
    assert saved.deal.financing_type == "AGENCY_FINANCING"
    assert saved.deal.monthly_installment_ars == 421500.0

    # Turno 2: el system prompt ya incluye la Ficha viva con motorbikeId=1 y 6 cuotas
    await uc.execute(HandleSalesTurnCommand(chat_id="chat-deal", user_message="dale cerramos"))
    assert "motorbikeId=1 (Honda Wave 110S (2026)" in captured_system_prompts[-1]
    assert "cuotas=6" in captured_system_prompts[-1]


async def test_guardrail_blocks_fake_chat_id_as_contact_and_ignores_hallucinated_salary():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    notifier = FakeNotifier()

    seen_salaries: list[float | None] = []

    class SalarySpyCatalog(FakeCatalog):
        async def calculate_financing(self, **kwargs):
            seen_salaries.append(kwargs.get("net_salary_ars"))
            return {"motorbikeId": 1, "monthlyInstallmentArs": 421500.0, "eligibility": "SALARY_NOT_PROVIDED"}

    catalog = SalarySpyCatalog()
    llm = SequenceFakeLlm(
        [
            # Turno 1: LLM intenta inventar netSalaryArs=150000 sin boleta en sesión
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-sal",
                        name="calculate_financing",
                        arguments={
                            "motorbikeId": 1,
                            "installments": 6,
                            "financingType": "AGENCY_FINANCING",
                            "netSalaryArs": 150000,
                        },
                    )
                ]
            ),
            LlmStepResponse(content="La cuota es $421.500; subí tu boleta para validar."),
            # Turno 2: LLM intenta crear lead poniendo chatId como contacto
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-lead-bad-contact",
                        name="create_sales_lead",
                        arguments={
                            "idempotencyKey": "k-1",
                            "chatId": "chat-guard",
                            "motorbikeId": 1,
                            "installments": 6,
                            "customerAccepted": True,
                            "customerName": "Walter Vega",
                            "customerDni": "40274643",
                            "customerContact": "chat-guard",
                        },
                    )
                ]
            ),
        ]
    )
    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=catalog)
    uc = HandleSalesTurnUseCase(memory, repo, workflow, notifier)

    await uc.execute(HandleSalesTurnCommand(chat_id="chat-guard", user_message="cotizame en 6"))
    assert seen_salaries == [None]  # Ignoró el sueldo inventado por el LLM

    reply2 = await uc.execute(HandleSalesTurnCommand(chat_id="chat-guard", user_message="cerramos"))
    assert catalog.created_leads == []  # Bloqueó create_sales_lead por contacto falso
    assert "teléfono" in reply2.reply.lower() or "whatsapp" in reply2.reply.lower()


async def test_guardrail_blocks_agency_financing_lead_without_salary_document():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    catalog = FakeCatalog()
    llm = SequenceFakeLlm(
        [
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-agency-no-pdf",
                        name="create_sales_lead",
                        arguments={
                            "idempotencyKey": "k-no-pdf",
                            "chatId": "chat-no-pdf",
                            "motorbikeId": 2,
                            "installments": 12,
                            "financingType": "AGENCY_FINANCING",
                            "customerAccepted": True,
                            "customerName": "Walter Vega",
                            "customerDni": "40274642",
                            "customerContact": "381417005",
                        },
                    )
                ]
            ),
            # Con tarjeta de crédito SÍ debe permitir sin recibo de sueldo
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-card-ok",
                        name="create_sales_lead",
                        arguments={
                            "idempotencyKey": "k-card-ok",
                            "chatId": "chat-no-pdf",
                            "motorbikeId": 2,
                            "installments": 12,
                            "financingType": "CREDIT_CARD",
                            "customerAccepted": True,
                            "customerName": "Walter Vega",
                            "customerDni": "40274642",
                            "customerContact": "381417005",
                        },
                    )
                ]
            ),
            LlmStepResponse(content="¡Listo Walter! Reserva VTA-2026-ABC123 confirmada con tarjeta."),
        ]
    )
    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=catalog)
    uc = HandleSalesTurnUseCase(memory, repo, workflow, FakeNotifier())

    r1 = await uc.execute(
        HandleSalesTurnCommand(
            chat_id="chat-no-pdf",
            user_message="mi nombre es Walter Vega, dni 40274642, tel 381417005, ya te paso el archivo",
        )
    )
    assert catalog.created_leads == []
    assert "recibo de sueldo" in r1.reply.lower()

    r2 = await uc.execute(
        HandleSalesTurnCommand(chat_id="chat-no-pdf", user_message="mejor la saco con tarjeta en 12")
    )
    assert len(catalog.created_leads) == 1
    assert r2.sales_lead_code == "VTA-2026-ABC123"


async def test_deal_draft_preserves_exact_quotes_per_bike_without_mixing():
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    notifier = FakeNotifier()

    class MultiBikeQuoteCatalog(FakeCatalog):
        async def calculate_financing(self, **kwargs):
            bid = kwargs["motorbike_id"]
            if bid == 1:
                return {
                    "motorbikeId": 1,
                    "motorbikeLabel": "Honda Wave 110S (2026)",
                    "financingType": "AGENCY_FINANCING",
                    "installments": 6,
                    "listPriceArs": 2950000.0,
                    "registrationCostArs": 191750.0,
                    "formsAndPrepArs": 95000.0,
                    "onRoadPriceArs": 3236750.0,
                    "downPaymentArs": 590000.0,
                    "monthlyInstallmentArs": 421321.0,
                    "totalCashUpfrontArs": 876750.0,
                    "eligibility": "SALARY_NOT_PROVIDED",
                }
            return {
                "motorbikeId": 7,
                "motorbikeLabel": "Motomel Skua 150 (2026)",
                "financingType": "AGENCY_FINANCING",
                "installments": 6,
                "listPriceArs": 2800000.0,
                "registrationCostArs": 187000.0,
                "formsAndPrepArs": 90000.0,
                "onRoadPriceArs": 3077000.0,
                "downPaymentArs": 560000.0,
                "monthlyInstallmentArs": 400280.0,
                "totalCashUpfrontArs": 847000.0,
                "eligibility": "SALARY_NOT_PROVIDED",
            }

    captured_prompts: list[str] = []

    class CapturingLlm(SequenceFakeLlm):
        async def reason_step(self, messages, tools):
            captured_prompts.append(messages[0]["content"])
            return await super().reason_step(messages, tools)

    llm = CapturingLlm(
        [
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-wave",
                        name="calculate_financing",
                        arguments={"motorbikeId": 1, "installments": 6, "financingType": "AGENCY_FINANCING"},
                    )
                ]
            ),
            LlmStepResponse(content="Cotización Wave lista."),
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-skua",
                        name="calculate_financing",
                        arguments={"motorbikeId": 7, "installments": 6, "financingType": "AGENCY_FINANCING"},
                    )
                ]
            ),
            LlmStepResponse(content="Cotización Skua lista."),
            LlmStepResponse(content="Comparación lista sin mezclar números."),
        ]
    )

    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=MultiBikeQuoteCatalog())
    uc = HandleSalesTurnUseCase(memory, repo, workflow, notifier)

    await uc.execute(HandleSalesTurnCommand(chat_id="chat-cmp", user_message="cotizame la wave en 6"))
    await uc.execute(HandleSalesTurnCommand(chat_id="chat-cmp", user_message="y la skua 150 en 6?"))
    await uc.execute(HandleSalesTurnCommand(chat_id="chat-cmp", user_message="cual me conviene?"))

    saved = await memory.get("chat-cmp")
    assert saved is not None
    assert 1 in saved.deal.quotes_by_bike
    assert 7 in saved.deal.quotes_by_bike
    final_prompt = captured_prompts[-1]
    assert "CATÁLOGO REAL EN STOCK HOY" in captured_prompts[0]
    assert "ID 1: Honda Wave 110S (2026) | 110cc" in captured_prompts[0]
    assert "Moto ID 1: Honda Wave 110S (2026)" in final_prompt
    assert "en_mano=$876,750" in final_prompt
    assert "Moto ID 7: Motomel Skua 150 (2026)" in final_prompt
    assert "en_mano=$847,000" in final_prompt


async def test_auto_minimum_down_payment_is_not_carried_over_when_including_registration():
    """Si el cliente nunca dijo un anticipo, arrastrar el mínimo viejo al incluir patentamiento debe limpiarse a None."""
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    notifier = FakeNotifier()

    received_down_payments: list[float | None] = []

    class TrackingCatalog(FakeCatalog):
        async def calculate_financing(self, **kwargs):
            received_down_payments.append(kwargs.get("down_payment_ars"))
            include_reg = bool(kwargs.get("include_registration_in_financing", False))
            min_dp = 647350.0 if include_reg else 590000.0
            dp = kwargs.get("down_payment_ars")
            return {
                "motorbikeId": 1,
                "motorbikeLabel": "Honda Wave 110S (2026)",
                "financingType": "AGENCY_FINANCING",
                "installments": 12,
                "listPriceArs": 2950000.0,
                "onRoadPriceArs": 3236750.0,
                "includeRegistrationInFinancing": include_reg,
                "downPaymentArs": min_dp if dp is None else dp,
                "monthlyInstallmentArs": 295000.0,
                "totalCashUpfrontArs": min_dp if include_reg else 876750.0,
                "eligibility": "SALARY_NOT_PROVIDED",
            }

    llm = SequenceFakeLlm(
        [
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-1",
                        name="calculate_financing",
                        arguments={"motorbikeId": 1, "installments": 12, "financingType": "AGENCY_FINANCING"},
                    )
                ]
            ),
            LlmStepResponse(content="Cotización inicial lista."),
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-2",
                        name="calculate_financing",
                        arguments={
                            "motorbikeId": 1,
                            "installments": 12,
                            "financingType": "AGENCY_FINANCING",
                            "downPaymentArs": 590000,
                            "includeRegistrationInFinancing": True,
                        },
                    )
                ]
            ),
            LlmStepResponse(content="Cotización con patentamiento incluido lista."),
        ]
    )

    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=TrackingCatalog())
    uc = HandleSalesTurnUseCase(memory, repo, workflow, notifier)

    await uc.execute(HandleSalesTurnCommand(chat_id="chat-dp", user_message="cotizame la wave en 12"))
    await uc.execute(HandleSalesTurnCommand(chat_id="chat-dp", user_message="y con patentamiento incluido?"))

    assert received_down_payments == [None, None]
    saved = await memory.get("chat-dp")
    assert saved is not None
    assert saved.deal.down_payment_ars == 647350.0
    assert saved.deal.down_payment_user_provided is False


async def test_placeholder_identity_values_in_create_sales_lead_are_rejected():
    """Si el LLM inventa placeholders ('Cliente', '00000000', 'cliente@example.com'), el guardrail debe pedir todos los datos reales."""
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    notifier = FakeNotifier()
    catalog = FakeCatalog()

    llm = SequenceFakeLlm(
        [
            LlmStepResponse(
                tool_calls=[
                    LlmToolCall(
                        id="tc-fake-lead",
                        name="create_sales_lead",
                        arguments={
                            "idempotencyKey": "k-1",
                            "chatId": "chat-ph",
                            "motorbikeId": 1,
                            "installments": 6,
                            "financingType": "AGENCY_FINANCING",
                            "customerAccepted": True,
                            "customerName": "Cliente",
                            "customerDni": "00000000",
                            "customerContact": "cliente@example.com",
                        },
                    )
                ]
            )
        ]
    )

    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=catalog)
    uc = HandleSalesTurnUseCase(memory, repo, workflow, notifier)

    res = await uc.execute(HandleSalesTurnCommand(chat_id="chat-ph", user_message="dale cerremos por la wave"))

    assert catalog.created_leads == []
    assert "nombre completo" in res.reply.lower()
    assert "dni" in res.reply.lower()
    assert "recibo de sueldo" in res.reply.lower()
    assert "ya anoté todos tus datos" not in res.reply.lower()

    saved = await memory.get("chat-ph")
    assert saved is not None
    assert saved.customer_name is None
    assert saved.customer_dni is None
    assert saved.deal.customer_contact is None


async def test_financing_type_persists_in_deal_from_user_message_and_updates_on_change():
    """Al decir 'no tengo tarjeta' queda AGENCY_FINANCING en el state y en el prompt; si luego dice 'con tarjeta', pasa a CREDIT_CARD."""
    memory = FakeSessionMemory()
    repo = FakeConversationRepo()
    notifier = FakeNotifier()

    captured_prompts: list[str] = []

    class CapturingLlm(SequenceFakeLlm):
        async def reason_step(self, messages, tools):
            captured_prompts.append(messages[0]["content"])
            return await super().reason_step(messages, tools)

    llm = CapturingLlm(
        [
            LlmStepResponse(content="Perfecto, vamos con financiación propia."),
            LlmStepResponse(content="Dale, cambiamos a tarjeta de crédito."),
        ]
    )

    workflow = LangGraphSalesWorkflowAdapter(llm=llm, catalog=FakeCatalog())
    uc = HandleSalesTurnUseCase(memory, repo, workflow, notifier)

    await uc.execute(
        HandleSalesTurnCommand(
            chat_id="chat-fin",
            user_message="no tengo tarjeta de credito asi que quiero financiar",
        )
    )
    s1 = await memory.get("chat-fin")
    assert s1 is not None
    assert s1.deal.financing_type == "AGENCY_FINANCING"
    assert "financingType=AGENCY_FINANCING" in captured_prompts[0]
    assert "YA ELEGIDA" in captured_prompts[0]

    await uc.execute(
        HandleSalesTurnCommand(
            chat_id="chat-fin",
            user_message="mejor pago con tarjeta de credito en 12 cuotas",
        )
    )
    s2 = await memory.get("chat-fin")
    assert s2 is not None
    assert s2.deal.financing_type == "CREDIT_CARD"
    assert "financingType=CREDIT_CARD" in captured_prompts[1]
