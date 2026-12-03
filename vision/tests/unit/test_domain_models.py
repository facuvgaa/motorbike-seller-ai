import pytest
from pydantic import ValidationError

from vision.application.commands.command import AnalyzeImageCommand, IngestImageCommand
from vision.domain.models.docs_model import (
    BoletaSueldoInfo,
    DocumentType,
    MotoInfo,
    VisionAnalysisResult,
)
from vision.domain.models.vision_events import VisionRequestedEvent
from vision.domain.prompts.vision_prompt import build_vision_system_prompt


def test_vision_analysis_result_valid_boleta():
    result = VisionAnalysisResult(
        doc_type=DocumentType.BOLETA_SUELDO,
        es_legible=True,
        confidence=0.98,
        resumen="Boleta de sueldo con neto de $1.727.750,99.",
        boleta_sueldo=BoletaSueldoInfo(
            empleador="Soluciones Tecnológicas del Sur S.A.",
            periodo="11/2026",
            sueldo_bruto=2005404.96,
            sueldo_neto=1727750.99,
            moneda="ARS",
            antiguedad="4 años",
        ),
    )

    assert result.doc_type == DocumentType.BOLETA_SUELDO
    assert result.boleta_sueldo is not None
    assert result.boleta_sueldo.sueldo_neto == 1727750.99
    assert result.moto is None
    assert result.dni is None


def test_vision_analysis_result_valid_moto():
    result = VisionAnalysisResult(
        doc_type=DocumentType.MOTO,
        es_legible=True,
        confidence=0.91,
        resumen="Honda Wave 110cc roja.",
        moto=MotoInfo(marca="Honda", modelo="Wave", cilindrada_cc=110, color="roja"),
    )

    assert result.moto is not None
    assert result.moto.marca == "Honda"
    assert result.moto.cilindrada_cc == 110


@pytest.mark.parametrize("bad_confidence", [-0.1, 1.5])
def test_vision_analysis_result_rejects_out_of_range_confidence(bad_confidence: float):
    with pytest.raises(ValidationError):
        VisionAnalysisResult(
            doc_type=DocumentType.NO_LEGIBLE,
            es_legible=False,
            confidence=bad_confidence,
            resumen="Borrosa",
        )


def test_analyze_command_from_event_preserves_fields():
    event = VisionRequestedEvent(
        chat_id="chat-42",
        image_id="uploads/2026-12-02/recibo.pdf",
        mime_type="application/pdf",
        user_message="me alcanza para financiar la Wave?",
    )

    cmd = AnalyzeImageCommand.from_event(event)

    assert cmd.event_id == event.event_id
    assert cmd.chat_id == "chat-42"
    assert cmd.image_id == "uploads/2026-12-02/recibo.pdf"
    assert cmd.mime_type == "application/pdf"
    assert cmd.user_message == "me alcanza para financiar la Wave?"


def test_ingest_command_is_immutable_and_rejects_empty_bytes():
    cmd = IngestImageCommand(
        chat_id="chat-1",
        image_bytes=b"123",
        mime_type="image/jpeg",
    )
    with pytest.raises(ValidationError):
        cmd.chat_id = "other"  # type: ignore[misc]

    with pytest.raises(ValidationError):
        IngestImageCommand(chat_id="chat-1", image_bytes=b"", mime_type="image/jpeg")


def test_build_vision_system_prompt_contains_all_categories_and_schema():
    prompt = build_vision_system_prompt()
    for doc_type in DocumentType:
        assert doc_type.value in prompt
    assert "boleta_sueldo" in prompt
    assert "VisionAnalysisResult" in prompt
