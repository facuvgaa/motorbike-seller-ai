from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # MinIO (local) / S3 (AWS)
    s3_endpoint: str | None = None
    s3_bucket: str = "motobike-vision"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    aws_region: str = "us-east-1"

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9094"
    kafka_vision_requests_topic: str = "vision.requests"
    kafka_vision_results_topic: str = "vision.results"
    kafka_vision_group_id: str = "vision-worker-group"

    # AWS Bedrock Mantle (OpenAI-compatible)
    bedrock_mantle_base_url: str = "https://bedrock-mantle.us-east-2.api.aws/v1"
    bedrock_vision_model: str = "qwen.qwen3-vl-235b-a22b-instruct"
    aws_bearer_token_bedrock: str | None = None
    bedrock_api_key: str | None = None

    # Langfuse (observabilidad de trazas, tokens y costo USD — opcional/fail-open)
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None
    langfuse_base_url: str | None = None
    langfuse_environment: str = "dev"

    @property
    def resolved_langfuse_base_url(self) -> str:
        return self.langfuse_base_url or self.langfuse_host or "https://cloud.langfuse.com"

    @property
    def resolved_bedrock_token(self) -> str:
        token = self.aws_bearer_token_bedrock or self.bedrock_api_key
        if not token:
            raise ValueError("Falta configurar BEDROCK_API_KEY o AWS_BEARER_TOKEN_BEDROCK en .env")
        return token