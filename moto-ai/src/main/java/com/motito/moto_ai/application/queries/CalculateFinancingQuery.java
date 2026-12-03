package com.motito.moto_ai.application.queries;

import java.math.BigDecimal;

public record CalculateFinancingQuery(
        Long motorbikeId,
        int installments,
        BigDecimal downPaymentArs,
        BigDecimal netSalaryArs,
        boolean includeRegistrationInFinancing
) {}
