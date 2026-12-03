package com.motito.moto_ai.domain.exceptions;

public class FinancingPlanNotFoundException extends RuntimeException {
    public FinancingPlanNotFoundException(int installments) {
        super("No existe plan de financiación activo para " + installments + " cuotas");
    }
}
