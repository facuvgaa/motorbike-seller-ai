package com.motito.moto_ai.domain.models;

import java.math.BigDecimal;

public record FinancingPlan(
        Long id,
        String name,
        int installments,
        BigDecimal annualNominalRatePct,
        BigDecimal minDownPaymentPct,
        BigDecimal maxInstallmentToIncomePct,
        boolean active
) {}
