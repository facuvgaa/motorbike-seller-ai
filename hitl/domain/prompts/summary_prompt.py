import json

from hitl.domain.models.bitacora_model import AiSummary


def build_bitacora_summary_prompt() -> str:
    schema = json.dumps(AiSummary.model_json_schema(), ensure_ascii=False)
    return (
        "Eres un analista comercial senior que prepara resúmenes ejecutivos para vendedores humanos "
        "de una concesionaria de motos en Argentina.\n\n"
        "Recibirás los datos de una oportunidad de venta y el historial de chat entre el cliente y el agente IA.\n"
        "Reglas:\n"
        "- En 'headline': redacta 1 frase corta con cliente, moto y modalidad (ej: 'Martín Fernández quiere Honda Wave 110S en 12 cuotas con tarjeta de crédito' o 'con financiación propia y recibo verificado').\n"
        "- En 'bullet_points': lista 3 a 5 puntos clave (modalidad Tarjeta/Agencia/Contado, cuota, anticipo, patentamiento, sueldo neto si aplica, si aceptó).\n"
        "- En 'risk_flags': marca alertas concretas si existen: (1) INCONSISTENCIA DE MODELO O CUOTAS si `motorbike_label` o el precio de la ficha NO coinciden con la moto que el cliente pidió en el chat, (2) falta DNI o contacto real (si `customer_contact` parece un chat_id), (3) falta boleta en S3 SOLO si es financiación propia de la agencia — NO marques falta de boleta si paga con Tarjeta de Crédito o Contado. Si no hay riesgos, deja lista vacía [].\n"
        "- En 'recommended_action': 'APPROVE' SOLO si el modelo de moto, cuotas, DNI y contacto coinciden 100% con el chat; 'REVIEW_CAREFULLY' si falta validar algún dato/documento; o 'REJECT' si el modelo de moto reservado no coincide con el pedido del cliente o hay inconsistencias graves.\n"
        "- Responde ÚNICAMENTE con un JSON válido que cumpla este schema:\n"
        f"{schema}"
    )
