package com.motito.moto_ai.infrastructure.adapters.in.rest;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.motito.moto_ai.application.queries.CalculateFinancingQuery;
import com.motito.moto_ai.application.queries.CalculateFinancingUseCase;
import com.motito.moto_ai.application.queries.SearchMotorbikesQuery;
import com.motito.moto_ai.application.queries.SearchMotorbikesUseCase;
import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;
import com.motito.moto_ai.domain.models.FinancingQuote;
import com.motito.moto_ai.domain.models.Motorbike;

@RestController
@RequestMapping("/api")
public class MotorbikeController {

    private final SearchMotorbikesUseCase searchMotorbikesUseCase;
    private final CalculateFinancingUseCase calculateFinancingUseCase;

    public MotorbikeController(
            SearchMotorbikesUseCase searchMotorbikesUseCase,
            CalculateFinancingUseCase calculateFinancingUseCase
    ) {
        this.searchMotorbikesUseCase = searchMotorbikesUseCase;
        this.calculateFinancingUseCase = calculateFinancingUseCase;
    }

    @GetMapping("/motorbikes")
    public List<Motorbike> searchMotorbikes(
            @RequestParam(required = false) String brand,
            @RequestParam(required = false) String model,
            @RequestParam(required = false) Integer maxDisplacementCc,
            @RequestParam(required = false) BigDecimal maxPriceArs,
            @RequestParam(defaultValue = "true") boolean onlyInStock
    ) {
        return searchMotorbikesUseCase.execute(
                new SearchMotorbikesQuery(brand, model, maxDisplacementCc, maxPriceArs, onlyInStock)
        );
    }

    @GetMapping("/financing/quote")
    public FinancingQuote calculateFinancing(
            @RequestParam Long motorbikeId,
            @RequestParam int installments,
            @RequestParam(defaultValue = "AGENCY_FINANCING") FinancingType financingType,
            @RequestParam(required = false) BigDecimal downPaymentArs,
            @RequestParam(required = false) BigDecimal netSalaryArs,
            @RequestParam(defaultValue = "false") boolean includeRegistrationInFinancing
    ) {
        return calculateFinancingUseCase.execute(
                new CalculateFinancingQuery(
                        motorbikeId,
                        installments,
                        financingType,
                        downPaymentArs,
                        netSalaryArs,
                        includeRegistrationInFinancing
                )
        );
    }
}
