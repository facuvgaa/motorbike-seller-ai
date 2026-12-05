package com.motito.moto_ai.infrastructure.adapters.out.persistence.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.entity.FinancingPlanEntity;

public interface SpringDataFinancingPlanRepository extends JpaRepository<FinancingPlanEntity, Long> {

    List<FinancingPlanEntity> findByActiveTrueOrderByInstallmentsAsc();

    Optional<FinancingPlanEntity> findByFinancingTypeAndInstallmentsAndActiveTrue(
            FinancingType financingType,
            int installments
    );

    boolean existsByFinancingTypeAndInstallments(FinancingType financingType, int installments);
}
