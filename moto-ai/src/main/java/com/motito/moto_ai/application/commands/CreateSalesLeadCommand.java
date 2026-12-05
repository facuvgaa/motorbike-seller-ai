package com.motito.moto_ai.application.commands;

import java.math.BigDecimal;

import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;

public record CreateSalesLeadCommand(
        String idempotencyKey,
        String chatId,
        Long motorbikeId,
        Integer installments,
        FinancingType financingType,
        BigDecimal downPaymentArs,
        BigDecimal netSalaryArs,
        boolean includeRegistrationInFinancing,
        boolean customerAccepted,
        String customerName,
        String customerContact,
        String documentS3Url,
        String observations
) {
    public CreateSalesLeadCommand {
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException("idempotencyKey es obligatorio para garantizar idempotencia");
        }
        if (chatId == null || chatId.isBlank()) {
            throw new IllegalArgumentException("chatId es obligatorio");
        }
        if (motorbikeId == null) {
            throw new IllegalArgumentException("motorbikeId es obligatorio");
        }
    }

    public FinancingType resolvedFinancingType() {
        return financingType != null ? financingType : FinancingType.AGENCY_FINANCING;
    }
}
