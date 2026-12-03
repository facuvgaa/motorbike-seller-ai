from vision.application.commands.command import AnalyzeImageCommand, IngestImageCommand
from vision.application.use_case.analyze_image import AnalyzeImageUseCase
from vision.application.use_case.ingest_image import IngestImageUseCase
from vision.domain.models.docs_model import (
    BoletaSueldoInfo,
    DocumentType,
    VisionAnalysisResult,
)
from vision.domain.models.vision_events import (
    VisionCompletedEvent,
    VisionRequestedEvent,
)
from vision.domain.ports.analyzer_port import VisionAnalyzerPort
from vision.domain.ports.event_publisher_port import EventPublisherPort
from vision.domain.ports.image_storage_port import ImageStoragePort


class FakeStorage(ImageStoragePort):
    def __init__(self, fail_download: bool = False) -> None:
        self.saved: dict[str, bytes] = {}
        self.fail_download = fail_download

    async def upload(self, data: bytes, mime_type: str) -> str:
        image_id = f"uploads/test/file.{mime_type.split('/')[-1]}"
        self.saved[image_id] = data
        return image_id

    async def download(self, image_id: str) -> bytes:
        if self.fail_download:
            raise RuntimeError("MinIO unreachable")
        return self.saved[image_id]


class FakeAnalyzer(VisionAnalyzerPort):
    def __init__(
        self,
        result: VisionAnalysisResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self._result = result
        self._error = error

    async def analyze(
        self,
        image_bytes: bytes,
        mime_type: str,
        user_message: str | None = None,
    ) -> VisionAnalysisResult:
        if self._error:
            raise self._error
        assert self._result is not None
        return self._result


class FakePublisher(EventPublisherPort):
    def __init__(self) -> None:
        self.requested_events: list[VisionRequestedEvent] = []
        self.completed_events: list[VisionCompletedEvent] = []

    async def publish_requested(self, event: VisionRequestedEvent) -> None:
        self.requested_events.append(event)

    async def publish_completed(self, event: VisionCompletedEvent) -> None:
        self.completed_events.append(event)


async def test_ingest_image_use_case_uploads_and_publishes_event():
    storage = FakeStorage()
    publisher = FakePublisher()
    use_case = IngestImageUseCase(storage=storage, publisher=publisher)

    command = IngestImageCommand(
        chat_id="chat-10",
        image_bytes=b"pdf-bytes",
        mime_type="application/pdf",
        user_message="esta es mi boleta",
    )

    event = await use_case.execute(command)

    assert event.chat_id == "chat-10"
    assert event.user_message == "esta es mi boleta"
    assert event.image_id in storage.saved
    assert storage.saved[event.image_id] == b"pdf-bytes"
    assert len(publisher.requested_events) == 1
    assert publisher.requested_events[0].event_id == event.event_id


async def test_analyze_image_use_case_happy_path():
    storage = FakeStorage()
    image_id = await storage.upload(b"raw-pdf", "application/pdf")
    expected = VisionAnalysisResult(
        doc_type=DocumentType.BOLETA_SUELDO,
        es_legible=True,
        confidence=0.97,
        resumen="Recibo válido.",
        boleta_sueldo=BoletaSueldoInfo(sueldo_neto=1500000.0),
    )
    analyzer = FakeAnalyzer(result=expected)
    publisher = FakePublisher()
    use_case = AnalyzeImageUseCase(
        storage=storage,
        analyzer=analyzer,
        publisher=publisher,
    )

    command = AnalyzeImageCommand(
        event_id="evt-1",
        chat_id="chat-10",
        image_id=image_id,
        mime_type="application/pdf",
        user_message="me alcanza?",
    )

    completed = await use_case.execute(command)

    assert completed.status == "OK"
    assert completed.event_id == "evt-1"
    assert completed.chat_id == "chat-10"
    assert completed.user_message == "me alcanza?"
    assert completed.analysis == expected
    assert completed.error_message is None
    assert len(publisher.completed_events) == 1


async def test_analyze_image_use_case_publishes_error_event_when_analyzer_fails():
    storage = FakeStorage()
    image_id = await storage.upload(b"corrupt", "image/jpeg")
    analyzer = FakeAnalyzer(error=RuntimeError("Bedrock timeout"))
    publisher = FakePublisher()
    use_case = AnalyzeImageUseCase(
        storage=storage,
        analyzer=analyzer,
        publisher=publisher,
    )

    command = AnalyzeImageCommand(
        event_id="evt-err",
        chat_id="chat-99",
        image_id=image_id,
        mime_type="image/jpeg",
        user_message="hola",
    )

    completed = await use_case.execute(command)

    assert completed.status == "ERROR"
    assert completed.analysis is None
    assert completed.error_message == "Bedrock timeout"
    assert completed.user_message == "hola"
    assert len(publisher.completed_events) == 1
    assert publisher.completed_events[0].status == "ERROR"
