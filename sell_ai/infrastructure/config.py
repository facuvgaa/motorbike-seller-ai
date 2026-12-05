from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Redis (memoria caliente de sesión)
    redis_url: str = "redis://localhost:6379/0"
    redis_session_ttl_seconds: int = 3600

    # PostgreSQL (persistencia duradera de conversaciones)
    sell_ai_database_url: str = (
        "postgresql+psycopg://moto-admin:secret123@localhost:5432/motobike_db"
    )

    # MCP moto-ai (Java Spring AI SSE)
    mcp_moto_ai_url: str = "http://localhost:8080/sse"

    # AWS Bedrock Mantle
    bedrock_mantle_base_url: str = "https://bedrock-mantle.us-east-2.api.aws/v1"
    bedrock_sell_model: str = "qwen.qwen3-235b-a22b-2507"
    aws_bearer_token_bedrock: str | None = None
    bedrock_api_key: str | None = None

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9094"
    kafka_vision_results_topic: str = "vision.results"
    kafka_sell_replies_topic: str = "sell.replies"
    kafka_sell_group_id: str = "sell-ai-worker-group"

    # S3 bucket prefix (para armar documentS3Url a partir de image_id de vision)
    s3_bucket: str = "motobike-vision"

    # Langfuse (observabilidad de trazas, tokens y costo por token — opcional/fail-open)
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
            raise ValueError(
                "Falta configurar BEDROCK_API_KEY o AWS_BEARER_TOKEN_BEDROCK en .env"
            )
        return token
