from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Servicios internos
    moto_ai_base_url: str = "http://localhost:8080"
    sell_ai_base_url: str = "http://localhost:8003"

    # MinIO (local) / S3 (AWS) para Presigned URLs
    s3_endpoint: str | None = None
    s3_public_endpoint: str | None = None
    s3_bucket: str = "motobike-vision"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    aws_region: str = "us-east-1"
    presigned_url_ttl_seconds: int = 600

    # AWS Bedrock Mantle para resúmenes ejecutivos IA
    bedrock_mantle_base_url: str = "https://bedrock-mantle.us-east-2.api.aws/v1"
    bedrock_sell_model: str = "qwen.qwen3-235b-a22b-2507"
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
    def resolved_presign_endpoint(self) -> str | None:
        return self.s3_public_endpoint or self.s3_endpoint

    @property
    def resolved_bedrock_token(self) -> str | None:
        return self.aws_bearer_token_bedrock or self.bedrock_api_key
