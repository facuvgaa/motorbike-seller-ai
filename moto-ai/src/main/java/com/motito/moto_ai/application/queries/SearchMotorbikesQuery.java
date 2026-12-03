package com.motito.moto_ai.application.queries;

import java.math.BigDecimal;

public record SearchMotorbikesQuery(
        String brand,
        String model,
        Integer maxDisplacementCc,
        BigDecimal maxPriceArs,
        boolean onlyInStock
) {}
