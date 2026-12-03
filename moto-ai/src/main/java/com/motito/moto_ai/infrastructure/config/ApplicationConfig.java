package com.motito.moto_ai.infrastructure.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import com.motito.moto_ai.application.commands.CreateSalesLeadService;
import com.motito.moto_ai.application.commands.CreateSalesLeadUseCase;
import com.motito.moto_ai.application.commands.ReviewSalesLeadService;
import com.motito.moto_ai.application.commands.ReviewSalesLeadUseCase;
import com.motito.moto_ai.application.queries.CalculateFinancingService;
import com.motito.moto_ai.application.queries.CalculateFinancingUseCase;
import com.motito.moto_ai.application.queries.GetSalesLeadsService;
import com.motito.moto_ai.application.queries.GetSalesLeadsUseCase;
import com.motito.moto_ai.application.queries.SearchMotorbikesService;
import com.motito.moto_ai.application.queries.SearchMotorbikesUseCase;
import com.motito.moto_ai.domain.ports.FinancingPlanRepositoryPort;
import com.motito.moto_ai.domain.ports.MotorbikeRepositoryPort;
import com.motito.moto_ai.domain.ports.SalesLeadRepositoryPort;

@Configuration
public class ApplicationConfig {

    @Bean
    public TransactionTemplate transactionTemplate(PlatformTransactionManager transactionManager) {
        return new TransactionTemplate(transactionManager);
    }

    @Bean
    public SearchMotorbikesUseCase searchMotorbikesUseCase(MotorbikeRepositoryPort motorbikeRepository) {
        return new SearchMotorbikesService(motorbikeRepository);
    }

    @Bean
    public CalculateFinancingUseCase calculateFinancingUseCase(
            MotorbikeRepositoryPort motorbikeRepository,
            FinancingPlanRepositoryPort planRepository
    ) {
        return new CalculateFinancingService(motorbikeRepository, planRepository);
    }

    @Bean
    public GetSalesLeadsUseCase getSalesLeadsUseCase(SalesLeadRepositoryPort salesLeadRepository) {
        return new GetSalesLeadsService(salesLeadRepository);
    }

    @Bean
    public CreateSalesLeadUseCase createSalesLeadUseCase(
            MotorbikeRepositoryPort motorbikeRepository,
            FinancingPlanRepositoryPort planRepository,
            SalesLeadRepositoryPort salesLeadRepository,
            TransactionTemplate transactionTemplate
    ) {
        return new CreateSalesLeadService(
                motorbikeRepository,
                planRepository,
                salesLeadRepository,
                transactionTemplate
        );
    }

    @Bean
    public ReviewSalesLeadUseCase reviewSalesLeadUseCase(
            SalesLeadRepositoryPort salesLeadRepository,
            MotorbikeRepositoryPort motorbikeRepository,
            TransactionTemplate transactionTemplate
    ) {
        return new ReviewSalesLeadService(
                salesLeadRepository,
                motorbikeRepository,
                transactionTemplate
        );
    }
}
