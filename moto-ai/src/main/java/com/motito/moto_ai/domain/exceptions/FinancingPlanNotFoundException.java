package com.motito.moto_ai.domain.exceptions;

import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;

public class FinancingPlanNotFoundException extends RuntimeException {
    public FinancingPlanNotFoundException(int installments) {
        super("No existe plan de financiación activo para " + installments + " cuotas");
    }

    public FinancingPlanNotFoundException(FinancingType financingType, int installments) {
        super("No existe plan activo de tipo " + financingType + " para " + installments + " cuotas");
    }
}
