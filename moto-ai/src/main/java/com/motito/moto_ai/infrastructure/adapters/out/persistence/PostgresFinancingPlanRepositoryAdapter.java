package com.motito.moto_ai.infrastructure.adapters.out.persistence;

import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Component;

import com.motito.moto_ai.domain.models.FinancingPlan;
import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;
import com.motito.moto_ai.domain.ports.FinancingPlanRepositoryPort;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.entity.FinancingPlanEntity;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.repository.SpringDataFinancingPlanRepository;

@Component
public class PostgresFinancingPlanRepositoryAdapter implements FinancingPlanRepositoryPort {

    private final SpringDataFinancingPlanRepository repository;

    public PostgresFinancingPlanRepositoryAdapter(SpringDataFinancingPlanRepository repository) {
        this.repository = repository;
    }

    @Override
    public List<FinancingPlan> findAllActive() {
        return repository.findByActiveTrueOrderByInstallmentsAsc().stream()
                .map(this::toDomain)
                .toList();
    }

    @Override
    public Optional<FinancingPlan> findActiveByFinancingTypeAndInstallments(
            FinancingType financingType,
            int installments
    ) {
        return repository.findByFinancingTypeAndInstallmentsAndActiveTrue(financingType, installments)
                .map(this::toDomain);
    }

    private FinancingPlan toDomain(FinancingPlanEntity e) {
        return new FinancingPlan(
                e.getId(),
                e.getName(),
                e.getFinancingType(),
                e.getInstallments(),
                e.getAnnualNominalRatePct(),
                e.getMinDownPaymentPct(),
                e.getMaxInstallmentToIncomePct(),
                e.isRequiresSalaryProof(),
                e.isActive()
        );
    }
}
