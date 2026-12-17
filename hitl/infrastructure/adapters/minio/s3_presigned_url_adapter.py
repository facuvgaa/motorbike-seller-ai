import asyncio

import boto3
from botocore.config import Config

from hitl.domain.ports.presigned_url_port import PresignedUrlPort


class S3PresignedUrlAdapter(PresignedUrlPort):
    """Genera URLs prefirmadas temporales de MinIO/S3 sin hacer público el bucket."""

    def __init__(
        self,
        default_bucket: str,
        region: str,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
    ) -> None:
        self._default_bucket = default_bucket
        resolved_endpoint = endpoint_url or f"https://s3.{region}.amazonaws.com"
        kwargs: dict = {
            "region_name": region,
            "endpoint_url": resolved_endpoint,
            "config": Config(signature_version="s3v4"),
        }
        if access_key and secret_key:
            kwargs["aws_access_key_id"] = access_key
            kwargs["aws_secret_access_key"] = secret_key

        self._client = boto3.client("s3", **kwargs)

    def parse_bucket_and_key(self, s3_url_or_key: str) -> tuple[str, str]:
        cleaned = s3_url_or_key.strip()
        if cleaned.startswith("s3://"):
            without_scheme = cleaned[len("s3://") :]
            parts = without_scheme.split("/", 1)
            if len(parts) == 2 and parts[0] and parts[1]:
                return parts[0], parts[1]
        return self._default_bucket, cleaned.lstrip("/")

    async def generate_url(
        self,
        s3_url_or_key: str,
        expires_in_seconds: int = 600,
    ) -> str | None:
        if not s3_url_or_key or not s3_url_or_key.strip():
            return None
        if s3_url_or_key.startswith(("http://", "https://")):
            return s3_url_or_key

        bucket, key = self.parse_bucket_and_key(s3_url_or_key)

        def _sign() -> str:
            return self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": key},
                ExpiresIn=expires_in_seconds,
            )

        return await asyncio.to_thread(_sign)
