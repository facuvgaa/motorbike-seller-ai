from abc import ABC, abstractmethod


class ImageStoragePort(ABC):
    @abstractmethod
    async def upload(self, data: bytes, mime_type: str) -> str:
        """Guarda los bytes y devuelve el image_id generado."""
        ...

    @abstractmethod
    async def download(self, image_id: str) -> bytes:
        """Descarga los bytes de una imagen dado su image_id."""
        ...