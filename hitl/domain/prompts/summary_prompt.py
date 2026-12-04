import json

from hitl.domain.models.bitacora_model import AiSummary


def build_bitacora_summary_prompt() -> str:
    schema = json.dumps(AiSummary.model_json_schema(), ensure_ascii=False)
    return (
        "Eres un analista comercial senior que prepara resúmenes ejecutivos para vendedores humanos "
        "de una concesionaria de motos en Argentina.\n\n"
        "Recibirás los datos de una oportunidad de venta y el historial de chat entre el cliente y el agente IA.\n"
        "Reglas:\n"
        "- En 'headline': redacta 1 frase corta con cliente, moto y modalidad (ej: 'Martín Fernández quiere Honda Wave 110S en 12 cuotas con recibo verificado').\n"
        "- En 'bullet_points': lista 3 a 5 puntos clave (cuota, anticipo, patentamiento, sueldo neto, si aceptó).\n"
        "- En 'risk_flags': marca alertas concretas si existen (ej: falta DNI, falta boleta en S3, anticipo ajustado, dudas del cliente). Si no hay riesgos, deja lista vacía [].\n"
        "- En 'recommended_action': 'APPROVE' si está todo completo y consistente, 'REVIEW_CAREFULLY' si falta validar algún documento/dato, o 'REJECT' si hay inconsistencias graves.\n"
        "- Responde ÚNICAMENTE con un JSON válido que cumpla este schema:\n"
        f"{schema}"
    )
