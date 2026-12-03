package com.motito.moto_ai.domain.ports;

import java.util.List;
import java.util.Optional;

import com.motito.moto_ai.domain.models.FinancingPlan;

public interface FinancingPlanRepositoryPort {
    List<FinancingPlan> findAllActive();

    Optional<FinancingPlan> findActiveByInstallments(int installments);
}
