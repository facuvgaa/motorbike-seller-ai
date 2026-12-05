package com.motito.moto_ai.infrastructure.adapters.in.mcp;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

import com.motito.moto_ai.application.commands.CreateSalesLeadCommand;
import com.motito.moto_ai.application.commands.CreateSalesLeadUseCase;
import com.motito.moto_ai.application.queries.CalculateFinancingQuery;
import com.motito.moto_ai.application.queries.CalculateFinancingUseCase;
import com.motito.moto_ai.application.queries.SearchMotorbikesQuery;
import com.motito.moto_ai.application.queries.SearchMotorbikesUseCase;
import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;
import com.motito.moto_ai.domain.models.FinancingQuote;
import com.motito.moto_ai.domain.models.Motorbike;
import com.motito.moto_ai.domain.models.SalesLead;

@Component
public class MotorbikeMcpToolAdapter {

    private final SearchMotorbikesUseCase searchMotorbikesUseCase;
    private final CalculateFinancingUseCase calculateFinancingUseCase;
    private final CreateSalesLeadUseCase createSalesLeadUseCase;

    public MotorbikeMcpToolAdapter(
            SearchMotorbikesUseCase searchMotorbikesUseCase,
            CalculateFinancingUseCase calculateFinancingUseCase,
            CreateSalesLeadUseCase createSalesLeadUseCase
    ) {
        this.searchMotorbikesUseCase = searchMotorbikesUseCase;
        this.calculateFinancingUseCase = calculateFinancingUseCase;
        this.createSalesLeadUseCase = createSalesLeadUseCase;
    }

    @McpTool(
            name = "search_motorbikes",
            description = "Busca motos en el catálogo de la concesionaria por marca, modelo, cilindrada máxima, precio máximo en ARS y disponibilidad de stock."
    )
    public List<Motorbike> searchMotorbikes(
            @McpToolParam(required = false, description = "Marca de la moto (ej: Honda, Yamaha, Bajaj, Zanella)") String brand,
            @McpToolParam(required = false, description = "Modelo parcial o completo (ej: Wave, Tornado, FZ)") String model,
            @McpToolParam(required = false, description = "Cilindrada máxima en cc (ej: 150, 250)") Integer maxDisplacementCc,
            @McpToolParam(required = false, description = "Precio máximo en ARS") BigDecimal maxPriceArs,
            @McpToolParam(required = false, description = "Si true, devuelve solo motos con stock > 0") Boolean onlyInStock
    ) {
        return searchMotorbikesUseCase.execute(new SearchMotorbikesQuery(
                brand,
                model,
                maxDisplacementCc,
                maxPriceArs,
                onlyInStock == null || onlyInStock
        ));
    }

    @McpTool(
            name = "calculate_financing",
            description = "Calcula cuotas y precio puesto en calle (patentamiento 6.5% + formularios). Soporta dos modalidades: CREDIT_CARD (3, 6, 12 o 18 cuotas con tarjeta de crédito, sin anticipo obligatorio ni recibo de sueldo) y AGENCY_FINANCING (6, 12, 18 o 24 cuotas con financiación propia de la agencia, requiere recibo de sueldo y anticipo mínimo)."
    )
    public FinancingQuote calculateFinancing(
            @McpToolParam(required = true, description = "ID numérico de la moto obtenido desde search_motorbikes") Long motorbikeId,
            @McpToolParam(required = true, description = "Cantidad de cuotas: 3, 6, 12 o 18 para CREDIT_CARD; 6, 12, 18 o 24 para AGENCY_FINANCING") int installments,
            @McpToolParam(required = false, description = "Modalidad: CREDIT_CARD (tarjeta de crédito, sin anticipo ni recibo) o AGENCY_FINANCING (financiación propia de la agencia con boleta de sueldo). Default: AGENCY_FINANCING") String financingType,
            @McpToolParam(required = false, description = "Anticipo en ARS que entrega el cliente (opcional/0 para CREDIT_CARD)") BigDecimal downPaymentArs,
            @McpToolParam(required = false, description = "Sueldo neto en ARS extraído de la boleta por vision (solo necesario para AGENCY_FINANCING)") BigDecimal netSalaryArs,
            @McpToolParam(required = false, description = "true para incluir patentamiento + formularios en las cuotas; false (default) si el cliente los paga en mano al retirar") Boolean includeRegistrationInFinancing
    ) {
        return calculateFinancingUseCase.execute(new CalculateFinancingQuery(
                motorbikeId,
                installments,
                parseFinancingType(financingType),
                downPaymentArs,
                netSalaryArs,
                Boolean.TRUE.equals(includeRegistrationInFinancing)
        ));
    }

    @McpTool(
            name = "create_sales_lead",
            description = "Registra un anuncio de venta Human-in-the-Loop (con moto, patentamiento, modalidad tarjeta o financiación propia y URL S3 opcional) para que un vendedor humano cierre la operación. Idempotente por idempotencyKey."
    )
    public SalesLead createSalesLead(
            @McpToolParam(required = true, description = "Clave única idempotente del evento/turno para evitar duplicados en reintentos") String idempotencyKey,
            @McpToolParam(required = true, description = "ID de la conversación del cliente") String chatId,
            @McpToolParam(required = true, description = "ID de la moto seleccionada") Long motorbikeId,
            @McpToolParam(required = false, description = "Cantidad de cuotas ofrecidas (null o 0 si es contado)") Integer installments,
            @McpToolParam(required = false, description = "Modalidad de financiación si hay cuotas: CREDIT_CARD o AGENCY_FINANCING") String financingType,
            @McpToolParam(required = false, description = "Anticipo acordado en ARS (0 si es tarjeta sin anticipo)") BigDecimal downPaymentArs,
            @McpToolParam(required = false, description = "Sueldo neto en ARS validado por vision (solo si es AGENCY_FINANCING)") BigDecimal netSalaryArs,
            @McpToolParam(required = false, description = "true si patentamiento y formularios se incluyeron en las cuotas") Boolean includeRegistrationInFinancing,
            @McpToolParam(required = true, description = "true si el cliente aceptó la propuesta (reserva stock); false si solo solicita contacto") boolean customerAccepted,
            @McpToolParam(required = false, description = "Nombre del cliente") String customerName,
            @McpToolParam(required = false, description = "Teléfono, WhatsApp o email de contacto") String customerContact,
            @McpToolParam(required = false, description = "URL o clave S3/MinIO del documento (boleta, DNI o foto de permuta) guardado por vision") String documentS3Url,
            @McpToolParam(required = false, description = "Observaciones relevantes para el vendedor humano") String observations
    ) {
        return createSalesLeadUseCase.execute(new CreateSalesLeadCommand(
                idempotencyKey,
                chatId,
                motorbikeId,
                installments,
                parseFinancingType(financingType),
                downPaymentArs,
                netSalaryArs,
                Boolean.TRUE.equals(includeRegistrationInFinancing),
                customerAccepted,
                customerName,
                customerContact,
                documentS3Url,
                observations
        ));
    }

    private static FinancingType parseFinancingType(String raw) {
        if (raw == null || raw.isBlank()) {
            return FinancingType.AGENCY_FINANCING;
        }
        String normalized = raw.trim().toUpperCase();
        if (normalized.equals("CREDIT_CARD") || normalized.equals("TARJETA") || normalized.equals("CARD")) {
            return FinancingType.CREDIT_CARD;
        }
        return FinancingType.AGENCY_FINANCING;
    }
}
