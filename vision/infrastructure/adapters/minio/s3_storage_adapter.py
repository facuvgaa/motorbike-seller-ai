import asyncio
from datetime import datetime, timezone
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError

from vision.domain.ports.image_storage_port import ImageStoragePort

MIME_TO_EXT = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "application/pdf": "pdf",
}


class S3ImageStorageAdapter(ImageStoragePort):
    def __init__(
        self,
        bucket: str,
        region: str,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
    ) -> None:
        self._bucket = bucket
        kwargs: dict = {"region_name": region}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        if access_key and secret_key:
            kwargs["aws_access_key_id"] = access_key
            kwargs["aws_secret_access_key"] = secret_key

        self._client = boto3.client("s3", **kwargs)
        self._bucket_checked = False

    def _ensure_bucket_sync(self) -> None:
        if self._bucket_checked:
            return
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self._bucket)
        self._bucket_checked = True

    async def upload(self, data: bytes, mime_type: str) -> str:
        ext = MIME_TO_EXT.get(mime_type, "bin")
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        image_id = f"uploads/{today}/{uuid4()}.{ext}"

        def _put() -> None:
            self._ensure_bucket_sync()
            self._client.put_object(
                Bucket=self._bucket,
                Key=image_id,
                Body=data,
                ContentType=mime_type,
            )

        await asyncio.to_thread(_put)
        return image_id

    async def download(self, image_id: str) -> bytes:
        def _get() -> bytes:
            response = self._client.get_object(Bucket=self._bucket, Key=image_id)
            return response["Body"].read()

        return await asyncio.to_thread(_get)