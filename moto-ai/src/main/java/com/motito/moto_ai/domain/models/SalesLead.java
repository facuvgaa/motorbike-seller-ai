package com.motito.moto_ai.domain.models;

import java.math.BigDecimal;
import java.time.Instant;

/**
 * Anuncio de venta / oportunidad generada por el agente IA para cierre Human-in-the-Loop.
 */
public record SalesLead(
        Long id,
        String code,
        String idempotencyKey,
        String chatId,
        Long motorbikeId,
        String motorbikeLabel,
        Long financingPlanId,
        String financingPlanName,
        Integer installments,
        BigDecimal listPriceArs,
        BigDecimal registrationTotalArs,
        BigDecimal onRoadPriceArs,
        boolean includeRegistrationInFinancing,
        BigDecimal downPaymentArs,
        BigDecimal totalCashUpfrontArs,
        BigDecimal monthlyInstallmentArs,
        BigDecimal netSalaryArs,
        boolean customerAccepted,
        boolean stockReserved,
        String customerName,
        String customerContact,
        String documentS3Url,
        String observations,
        SalesLeadStatus status,
        String reviewedBy,
        String humanNotes,
        Instant createdAt,
        Instant reviewedAt
) {
    public enum SalesLeadStatus {
        PENDING_HUMAN_REVIEW,
        APPROVED_BY_HUMAN,
        REJECTED_BY_HUMAN
    }
}
