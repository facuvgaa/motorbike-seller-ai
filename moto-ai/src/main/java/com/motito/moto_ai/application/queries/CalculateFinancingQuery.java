package com.motito.moto_ai.application.queries;

import java.math.BigDecimal;

import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;

public record CalculateFinancingQuery(
        Long motorbikeId,
        int installments,
        FinancingType financingType,
        BigDecimal downPaymentArs,
        BigDecimal netSalaryArs,
        boolean includeRegistrationInFinancing
) {
    public FinancingType resolvedFinancingType() {
        return financingType != null ? financingType : FinancingType.AGENCY_FINANCING;
    }
}
