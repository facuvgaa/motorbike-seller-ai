from abc import ABC, abstractmethod

from vision.domain.models.docs_model import VisionAnalysisResult


class VisionAnalyzerPort(ABC):
    @abstractmethod
    async def analyze(
        self,
        image_bytes: bytes,
        mime_type: str,
        user_message: str | None = None,
    ) -> VisionAnalysisResult:
        """Analiza la imagen y devuelve el resultado estructurado del dominio."""
        ...