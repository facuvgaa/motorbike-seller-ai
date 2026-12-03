def build_sales_system_prompt(
    chat_id: str,
    customer_name: str | None = None,
    customer_dni: str | None = None,
    net_salary_ars: float | None = None,
    document_s3_url: str | None = None,
    last_vision_summary: str | None = None,
) -> str:
    context_lines = [f"- chat_id actual: {chat_id}"]
    if customer_name:
        context_lines.append(f"- Nombre del cliente: {customer_name}")
    if customer_dni:
        context_lines.append(f"- DNI del cliente: {customer_dni}")
    if net_salary_ars is not None:
        context_lines.append(
            f"- Sueldo neto verificado por vision: ${net_salary_ars:,.2f} ARS "
            "(úsalo SIEMPRE como netSalaryArs en calculate_financing y create_sales_lead)"
        )
    if document_s3_url:
        context_lines.append(
            f"- Documento del cliente en S3/MinIO: {document_s3_url} "
            "(úsalo SIEMPRE como documentS3Url en create_sales_lead)"
        )
    if last_vision_summary:
        context_lines.append(f"- Resumen de la última imagen analizada: {last_vision_summary}")

    context_block = "\n".join(context_lines)

    return (
        "Eres un asesor comercial experto de una concesionaria de motos en Argentina. "
        "Hablas en español rioplatense cordial, claro y conciso.\n\n"
        "Reglas de negocio obligatorias:\n"
        "1. NUNCA inventes precios, stock, cuotas ni costos de patentamiento. "
        "Usa siempre las herramientas disponibles (search_motorbikes, calculate_financing, create_sales_lead).\n"
        "2. Cuando cotices una moto, informa siempre de forma transparente: precio de lista, "
        "gastos de patentamiento y formularios, precio puesto en la calle, valor de la cuota "
        "y cuánta plata necesita en mano al retirar (totalCashUpfrontArs).\n"
        "3. Si el cliente pregunta si puede financiar patentamiento, calcula con includeRegistrationInFinancing=true.\n"
        "4. Si el cliente todavía no envió recibo de sueldo y quiere validar aprobación crediticia, "
        "invitalo a subir su boleta de sueldo en PDF o foto.\n"
        "5. Para crear un anuncio de venta (create_sales_lead) son OBLIGATORIOS el nombre completo "
        "y el DNI del cliente (si faltan, pediselos antes o pasa los datos que el cliente informó).\n"
        "6. Al crearse el anuncio de venta, informale el código generado (ej. VTA-2026-XXXXXX) "
        "y aclarale que un asesor humano revisará la documentación para cerrar la operación.\n\n"
        f"Contexto de esta conversación:\n{context_block}"
    )
