package com.motito.moto_ai.domain.models;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Desglose de gastos de puesta en calle en Argentina (patentamiento DNRPA + sellos + formularios/alistamiento).
 */
public record OnRoadCosts(
        BigDecimal listPriceArs,
        BigDecimal registrationFeeArs,
        BigDecimal formsAndPrepFeeArs,
        BigDecimal totalRegistrationAndFormsArs,
        BigDecimal onRoadPriceArs
) {
    public static final BigDecimal REGISTRATION_RATE_PCT = new BigDecimal("6.50");
    public static final BigDecimal MIN_REGISTRATION_FEE_ARS = new BigDecimal("150000.00");
    public static final BigDecimal FORMS_AND_PREP_FEE_ARS = new BigDecimal("95000.00");
    private static final BigDecimal HUNDRED = new BigDecimal("100");

    public static OnRoadCosts fromListPrice(BigDecimal listPriceArs) {
        BigDecimal safePrice = listPriceArs.setScale(2, RoundingMode.HALF_UP);
        BigDecimal calculatedReg = safePrice
                .multiply(REGISTRATION_RATE_PCT)
                .divide(HUNDRED, 2, RoundingMode.HALF_UP);
        BigDecimal registrationFee = calculatedReg.max(MIN_REGISTRATION_FEE_ARS);
        BigDecimal totalExtras = registrationFee.add(FORMS_AND_PREP_FEE_ARS).setScale(2, RoundingMode.HALF_UP);
        BigDecimal onRoad = safePrice.add(totalExtras).setScale(2, RoundingMode.HALF_UP);

        return new OnRoadCosts(
                safePrice,
                registrationFee,
                FORMS_AND_PREP_FEE_ARS,
                totalExtras,
                onRoad
        );
    }
}
