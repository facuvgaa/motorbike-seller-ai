package com.motito.moto_ai.domain.models;

import java.math.BigDecimal;

public record FinancingPlan(
        Long id,
        String name,
        FinancingType financingType,
        int installments,
        BigDecimal annualNominalRatePct,
        BigDecimal minDownPaymentPct,
        BigDecimal maxInstallmentToIncomePct,
        boolean requiresSalaryProof,
        boolean active
) {
    public enum FinancingType {
        /** Cuotas con tarjeta de crédito bancaria: sin anticipo obligatorio ni recibo de sueldo. */
        CREDIT_CARD,
        /** Financiación propia de la concesionaria: requiere recibo de sueldo (regla 30%) y anticipo mínimo. */
        AGENCY_FINANCING
    }
}
