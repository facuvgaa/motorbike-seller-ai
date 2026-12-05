package com.motito.moto_ai.domain.models;

import java.math.BigDecimal;

import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;

public record FinancingQuote(
        Long motorbikeId,
        String motorbikeLabel,
        BigDecimal listPriceArs,
        BigDecimal registrationFeeArs,
        BigDecimal formsAndPrepFeeArs,
        BigDecimal onRoadPriceArs,
        boolean includeRegistrationInFinancing,
        Long planId,
        String planName,
        FinancingType financingType,
        boolean requiresSalaryProof,
        int installments,
        BigDecimal annualNominalRatePct,
        BigDecimal downPaymentArs,
        BigDecimal totalCashUpfrontArs,
        BigDecimal financedAmountArs,
        BigDecimal monthlyInstallmentArs,
        BigDecimal totalPayableArs,
        BigDecimal netSalaryArs,
        BigDecimal installmentToIncomePct,
        FinancingEligibility eligibility,
        BigDecimal suggestedMinDownPaymentArs,
        String recommendation
) {
    public enum FinancingEligibility {
        APPROVED,
        NEEDS_HIGHER_DOWN_PAYMENT,
        INSUFFICIENT_DOWN_PAYMENT,
        SALARY_NOT_PROVIDED
    }
}
