from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from vision.application.use_case.ingest_image import IngestImageUseCase
from vision.infrastructure.adapters.kafka.kafka_publisher_adapter import (
    KafkaEventPublisherAdapter,
)
from vision.infrastructure.adapters.minio.s3_storage_adapter import (
    S3ImageStorageAdapter,
)
from vision.infrastructure.api.routes import router
from vision.infrastructure.config import Settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    storage = S3ImageStorageAdapter(
        bucket=settings.s3_bucket,
        region=settings.aws_region,
        endpoint_url=settings.s3_endpoint,
        access_key=settings.s3_access_key,
        secret_key=settings.s3_secret_key,
    )
    publisher = KafkaEventPublisherAdapter(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        requests_topic=settings.kafka_vision_requests_topic,
        results_topic=settings.kafka_vision_results_topic,
    )
    await publisher.start()
    app.state.ingest_use_case = IngestImageUseCase(storage=storage, publisher=publisher)
    try:
        yield
    finally:
        await publisher.stop()


app = FastAPI(title="Motobike Vision Service", lifespan=lifespan)
app.include_router(router)
Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=False
)
