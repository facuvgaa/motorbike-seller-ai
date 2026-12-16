import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from sell_ai.application.use_case.close_conversation import CloseConversationUseCase
from sell_ai.application.use_case.handle_sales_turn import HandleSalesTurnUseCase
from sell_ai.infrastructure.adapters.bedrock.bedrock_sales_llm_adapter import (
    BedrockSalesLlmAdapter,
)
from sell_ai.infrastructure.adapters.kafka.kafka_reply_producer_adapter import (
    KafkaChatNotifierAdapter,
    SseChatHub,
)
from sell_ai.infrastructure.adapters.kafka.kafka_vision_consumer import (
    KafkaVisionResultsConsumer,
)
from sell_ai.infrastructure.adapters.mcp.mcp_moto_catalog_adapter import (
    McpMotoCatalogAdapter,
)
from sell_ai.infrastructure.adapters.postgres.postgres_conversation_repository_adapter import (
    PostgresConversationRepositoryAdapter,
)
from sell_ai.infrastructure.adapters.redis.redis_session_memory_adapter import (
    RedisSessionMemoryAdapter,
)
from sell_ai.infrastructure.api.routes import router
from sell_ai.infrastructure.config import Settings
from sell_ai.infrastructure.observability.langfuse_tracker import langfuse_tracker
from sell_ai.infrastructure.workflows.langgraph_sales_workflow_adapter import (
    LangGraphSalesWorkflowAdapter,
)

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    langfuse_tracker.configure(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.resolved_langfuse_base_url,
        environment=settings.langfuse_environment,
    )
    sse_hub = SseChatHub(redis_url=settings.redis_url)

    session_memory = RedisSessionMemoryAdapter(
        redis_url=settings.redis_url,
        ttl_seconds=settings.redis_session_ttl_seconds,
    )
    conversation_repo = PostgresConversationRepositoryAdapter(
        database_url=settings.sell_ai_database_url,
    )
    catalog = McpMotoCatalogAdapter(sse_url=settings.mcp_moto_ai_url)
    llm = BedrockSalesLlmAdapter(
        base_url=settings.bedrock_mantle_base_url,
        api_key=settings.resolved_bedrock_token,
        model=settings.bedrock_sell_model,
    )
    workflow = LangGraphSalesWorkflowAdapter(
        llm=llm,
        catalog=catalog,
        s3_bucket=settings.s3_bucket,
    )
    notifier = KafkaChatNotifierAdapter(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        replies_topic=settings.kafka_sell_replies_topic,
        sse_hub=sse_hub,
    )
    await notifier.start()

    handle_turn_uc = HandleSalesTurnUseCase(
        session_memory=session_memory,
        conversation_repo=conversation_repo,
        workflow=workflow,
        notifier=notifier,
    )
    close_conv_uc = CloseConversationUseCase(
        session_memory=session_memory,
        conversation_repo=conversation_repo,
    )

    consumer = KafkaVisionResultsConsumer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        topic=settings.kafka_vision_results_topic,
        group_id=settings.kafka_sell_group_id,
        use_case=handle_turn_uc,
        sse_hub=sse_hub,
    )
    consumer_task = asyncio.create_task(consumer.run())

    app.state.sse_hub = sse_hub
    app.state.session_memory = session_memory
    app.state.conversation_repo = conversation_repo
    app.state.handle_turn_use_case = handle_turn_uc
    app.state.close_conversation_use_case = close_conv_uc

    try:
        yield
    finally:
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass
        await notifier.stop()
        await sse_hub.close()
        await session_memory.close()
        langfuse_tracker.flush()


app = FastAPI(title="Motobike Sell-AI Service", lifespan=lifespan)
app.include_router(router)
Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=False
)
