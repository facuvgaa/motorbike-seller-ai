package com.motito.moto_ai.domain.models;

import java.math.BigDecimal;

public record Motorbike(
        Long id,
        String brand,
        String model,
        int displacementCc,
        int year,
        String category,
        BigDecimal priceArs,
        int stock,
        boolean active
) {
    public boolean hasStock() {
        return active && stock > 0;
    }

    public Motorbike reserveOneUnit() {
        if (!hasStock()) {
            throw new com.motito.moto_ai.domain.exceptions.InsufficientStockException(
                    "Sin stock disponible para " + brand + " " + model
            );
        }
        return new Motorbike(id, brand, model, displacementCc, year, category, priceArs, stock - 1, active);
    }

    public Motorbike releaseOneUnit() {
        return new Motorbike(id, brand, model, displacementCc, year, category, priceArs, stock + 1, active);
    }
}
