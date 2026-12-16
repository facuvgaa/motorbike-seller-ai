from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from prometheus_fastapi_instrumentator import Instrumentator

from hitl.application.use_case.get_bitacora_detail import GetBitacoraDetailUseCase
from hitl.application.use_case.list_bitacora_entries import ListBitacoraEntriesUseCase
from hitl.application.use_case.review_bitacora_entry import ReviewBitacoraEntryUseCase
from hitl.infrastructure.adapters.bedrock.bedrock_summarizer_adapter import (
    BedrockChatSummarizerAdapter,
)
from hitl.infrastructure.adapters.http.moto_ai_client_adapter import (
    HttpMotoAiLeadAdapter,
)
from hitl.infrastructure.adapters.http.sell_ai_client_adapter import (
    HttpSellAiConversationAdapter,
)
from hitl.infrastructure.adapters.minio.s3_presigned_url_adapter import (
    S3PresignedUrlAdapter,
)
from hitl.infrastructure.api.routes import router
from hitl.infrastructure.config import Settings
from hitl.infrastructure.observability.langfuse_tracker import langfuse_tracker


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    langfuse_tracker.configure(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.resolved_langfuse_base_url,
        environment=settings.langfuse_environment,
    )
    lead_source = HttpMotoAiLeadAdapter(base_url=settings.moto_ai_base_url)
    conv_source = HttpSellAiConversationAdapter(base_url=settings.sell_ai_base_url)
    presigner = S3PresignedUrlAdapter(
        default_bucket=settings.s3_bucket,
        region=settings.aws_region,
        endpoint_url=settings.resolved_presign_endpoint,
        access_key=settings.s3_access_key,
        secret_key=settings.s3_secret_key,
    )
    summarizer = BedrockChatSummarizerAdapter(
        base_url=settings.bedrock_mantle_base_url,
        api_key=settings.resolved_bedrock_token,
        model=settings.bedrock_sell_model,
    )

    app.state.list_entries_use_case = ListBitacoraEntriesUseCase(
        lead_source=lead_source,
        presigner=presigner,
        presigned_ttl_seconds=settings.presigned_url_ttl_seconds,
    )
    app.state.get_detail_use_case = GetBitacoraDetailUseCase(
        lead_source=lead_source,
        conversation_source=conv_source,
        presigner=presigner,
        summarizer=summarizer,
        presigned_ttl_seconds=settings.presigned_url_ttl_seconds,
    )
    app.state.review_entry_use_case = ReviewBitacoraEntryUseCase(
        lead_source=lead_source,
        presigner=presigner,
        presigned_ttl_seconds=settings.presigned_url_ttl_seconds,
    )
    try:
        yield
    finally:
        langfuse_tracker.flush()


app = FastAPI(title="Motobike HITL Bitácora Service", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=False
)


@app.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(url="/docs")
