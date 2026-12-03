package com.motito.moto_ai.application.queries;

import com.motito.moto_ai.domain.models.FinancingQuote;

public interface CalculateFinancingUseCase {
    FinancingQuote execute(CalculateFinancingQuery query);
}
