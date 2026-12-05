package com.motito.moto_ai.infrastructure.adapters.in.rest;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import com.motito.moto_ai.application.commands.CreateSalesLeadCommand;
import com.motito.moto_ai.application.commands.CreateSalesLeadUseCase;
import com.motito.moto_ai.application.commands.ReviewSalesLeadCommand;
import com.motito.moto_ai.application.commands.ReviewSalesLeadCommand.Decision;
import com.motito.moto_ai.application.commands.ReviewSalesLeadUseCase;
import com.motito.moto_ai.application.queries.GetSalesLeadsUseCase;
import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;
import com.motito.moto_ai.domain.models.SalesLead;
import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;

/**
 * API REST de Anuncios de Venta (Human-in-the-Loop):
 * permite al panel de vendedores humanos revisar, aprobar o rechazar oportunidades
 * generadas por el agente IA (con moto, financiación, observaciones y documento S3).
 */
@RestController
@RequestMapping("/api/sales-leads")
public class SalesLeadController {

    private final CreateSalesLeadUseCase createSalesLeadUseCase;
    private final GetSalesLeadsUseCase getSalesLeadsUseCase;
    private final ReviewSalesLeadUseCase reviewSalesLeadUseCase;

    public SalesLeadController(
            CreateSalesLeadUseCase createSalesLeadUseCase,
            GetSalesLeadsUseCase getSalesLeadsUseCase,
            ReviewSalesLeadUseCase reviewSalesLeadUseCase
    ) {
        this.createSalesLeadUseCase = createSalesLeadUseCase;
        this.getSalesLeadsUseCase = getSalesLeadsUseCase;
        this.reviewSalesLeadUseCase = reviewSalesLeadUseCase;
    }

    @GetMapping
    public List<SalesLead> list(@RequestParam(required = false) SalesLeadStatus status) {
        return getSalesLeadsUseCase.list(status);
    }

    @GetMapping("/{code}")
    public SalesLead getByCode(@PathVariable String code) {
        return getSalesLeadsUseCase.getByCode(code);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public SalesLead create(
            @RequestHeader(name = "Idempotency-Key", required = false) String headerIdempotencyKey,
            @RequestBody CreateSalesLeadRequest body
    ) {
        String resolvedKey = (headerIdempotencyKey != null && !headerIdempotencyKey.isBlank())
                ? headerIdempotencyKey
                : body.idempotencyKey();

        return createSalesLeadUseCase.execute(new CreateSalesLeadCommand(
                resolvedKey,
                body.chatId(),
                body.motorbikeId(),
                body.installments(),
                body.financingType(),
                body.downPaymentArs(),
                body.netSalaryArs(),
                Boolean.TRUE.equals(body.includeRegistrationInFinancing()),
                body.customerAccepted(),
                body.customerName(),
                body.customerContact(),
                body.documentS3Url(),
                body.observations()
        ));
    }

    @PatchMapping("/{code}/review")
    public SalesLead review(@PathVariable String code, @RequestBody ReviewSalesLeadRequest body) {
        return reviewSalesLeadUseCase.execute(new ReviewSalesLeadCommand(
                code,
                body.decision(),
                body.reviewedBy(),
                body.humanNotes()
        ));
    }

    public record CreateSalesLeadRequest(
            String idempotencyKey,
            String chatId,
            Long motorbikeId,
            Integer installments,
            FinancingType financingType,
            BigDecimal downPaymentArs,
            BigDecimal netSalaryArs,
            Boolean includeRegistrationInFinancing,
            boolean customerAccepted,
            String customerName,
            String customerContact,
            String documentS3Url,
            String observations
    ) {}

    public record ReviewSalesLeadRequest(
            Decision decision,
            String reviewedBy,
            String humanNotes
    ) {}
}
