import asyncio
import logging

from vision.application.use_case.analyze_image import AnalyzeImageUseCase
from vision.infrastructure.adapters.bedrock.bedrock_analyzer_adapter import (
    BedrockVisionAnalyzer,
)
from vision.infrastructure.adapters.kafka.kafka_consumer import KafkaVisionConsumer
from vision.infrastructure.adapters.kafka.kafka_publisher_adapter import (
    KafkaEventPublisherAdapter,
)
from vision.infrastructure.adapters.minio.s3_storage_adapter import (
    S3ImageStorageAdapter,
)
from vision.infrastructure.config import Settings
from vision.infrastructure.observability.langfuse_tracker import langfuse_tracker

logging.basicConfig(level=logging.INFO)


async def main() -> None:
    settings = Settings()
    langfuse_tracker.configure(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.resolved_langfuse_base_url,
        environment=settings.langfuse_environment,
    )
    storage = S3ImageStorageAdapter(
        bucket=settings.s3_bucket,
        region=settings.aws_region,
        endpoint_url=settings.s3_endpoint,
        access_key=settings.s3_access_key,
        secret_key=settings.s3_secret_key,
    )
    analyzer = BedrockVisionAnalyzer(
        base_url=settings.bedrock_mantle_base_url,
        api_key=settings.resolved_bedrock_token,
        model=settings.bedrock_vision_model,
    )
    publisher = KafkaEventPublisherAdapter(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        requests_topic=settings.kafka_vision_requests_topic,
        results_topic=settings.kafka_vision_results_topic,
    )
    use_case = AnalyzeImageUseCase(
        storage=storage,
        analyzer=analyzer,
        publisher=publisher,
    )
    consumer = KafkaVisionConsumer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        topic=settings.kafka_vision_requests_topic,
        group_id=settings.kafka_vision_group_id,
        use_case=use_case,
    )

    await publisher.start()
    try:
        await consumer.run()
    finally:
        await publisher.stop()
        langfuse_tracker.flush()


if __name__ == "__main__":
    asyncio.run(main())
