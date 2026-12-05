package com.motito.moto_ai.application.queries;

import com.motito.moto_ai.domain.exceptions.FinancingPlanNotFoundException;
import com.motito.moto_ai.domain.exceptions.MotorbikeNotFoundException;
import com.motito.moto_ai.domain.models.FinancingCalculator;
import com.motito.moto_ai.domain.models.FinancingPlan;
import com.motito.moto_ai.domain.models.FinancingQuote;
import com.motito.moto_ai.domain.models.Motorbike;
import com.motito.moto_ai.domain.ports.FinancingPlanRepositoryPort;
import com.motito.moto_ai.domain.ports.MotorbikeRepositoryPort;

public class CalculateFinancingService implements CalculateFinancingUseCase {

    private final MotorbikeRepositoryPort motorbikeRepository;
    private final FinancingPlanRepositoryPort planRepository;

    public CalculateFinancingService(
            MotorbikeRepositoryPort motorbikeRepository,
            FinancingPlanRepositoryPort planRepository
    ) {
        this.motorbikeRepository = motorbikeRepository;
        this.planRepository = planRepository;
    }

    @Override
    public FinancingQuote execute(CalculateFinancingQuery query) {
        Motorbike bike = motorbikeRepository.findById(query.motorbikeId())
                .orElseThrow(() -> new MotorbikeNotFoundException(query.motorbikeId()));
        var type = query.resolvedFinancingType();
        FinancingPlan plan = planRepository.findActiveByFinancingTypeAndInstallments(type, query.installments())
                .orElseThrow(() -> new FinancingPlanNotFoundException(type, query.installments()));

        return FinancingCalculator.calculate(
                bike,
                plan,
                query.downPaymentArs(),
                query.netSalaryArs(),
                query.includeRegistrationInFinancing()
        );
    }
}
