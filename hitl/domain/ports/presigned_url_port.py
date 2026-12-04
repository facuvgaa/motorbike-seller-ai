from abc import ABC, abstractmethod


class PresignedUrlPort(ABC):
    """Puerto para generar URLs prefirmadas temporales de imágenes/PDFs en S3/MinIO."""

    @abstractmethod
    async def generate_url(
        self,
        s3_url_or_key: str,
        expires_in_seconds: int = 600,
    ) -> str | None:
        ...
