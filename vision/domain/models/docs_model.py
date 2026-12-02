from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    MOTO = "MOTO"
    BOLETA_SUELDO = "BOLETA_SUELDO"
    DNI = "DNI"
    OTRO = "OTRO"
    NO_LEGIBLE = "NO_LEGIBLE"

class MotoInfo(BaseModel):
    marca: str | None = None
    modelo: str | None = None
    cilindrada_cc: int | None = None
    anio_estimado: int | None = None
    color: str | None = None
    observaciones: str | None = None



class BoletaSueldoInfo(BaseModel):
    empleador: str | None = None
    periodo: str | None = None
    sueldo_bruto: float | None = None
    sueldo_neto: float | None = None
    moneda: str = "ARS"
    antiguedad: str | None = None
    observaciones: str | None = None


class DniInfo(BaseModel):
    nombre_completo: str | None = None
    numero_documento: str | None = None
    lado: Literal["FRENTE", "DORSO", "NO_DETERMINABLE"] = "NO_DETERMINABLE"
    observaciones: str | None = None


class VisionAnalysisResult(BaseModel):
    doc_type: DocumentType
    es_legible: bool
    confidence: float = Field(ge=0.0, le=1.0)
    resumen: str
    moto: MotoInfo | None = None
    boleta_sueldo: BoletaSueldoInfo | None = None
    dni: DniInfo | None = None