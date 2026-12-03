package com.motito.moto_ai.domain.models;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

import com.motito.moto_ai.domain.models.FinancingQuote.FinancingEligibility;

/**
 * Reglas puras de negocio para cálculo de puesta en calle (patentamiento + formularios),
 * financiación (sistema francés) y relación cuota / sueldo neto.
 */
public final class FinancingCalculator {

    private static final BigDecimal HUNDRED = new BigDecimal("100");
    private static final BigDecimal TWELVE = new BigDecimal("12");
    private static final MathContext MC = new MathContext(12, RoundingMode.HALF_UP);

    private FinancingCalculator() {}

    public static FinancingQuote calculate(
            Motorbike bike,
            FinancingPlan plan,
            BigDecimal downPaymentArs,
            BigDecimal netSalaryArs
    ) {
        return calculate(bike, plan, downPaymentArs, netSalaryArs, false);
    }

    public static FinancingQuote calculate(
            Motorbike bike,
            FinancingPlan plan,
            BigDecimal downPaymentArs,
            BigDecimal netSalaryArs,
            boolean includeRegistrationInFinancing
    ) {
        OnRoadCosts costs = OnRoadCosts.fromListPrice(bike.priceArs());
        BigDecimal baseAmount = includeRegistrationInFinancing ? costs.onRoadPriceArs() : costs.listPriceArs();

        BigDecimal safeDownPayment = downPaymentArs == null
                ? BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP)
                : downPaymentArs.max(BigDecimal.ZERO).setScale(2, RoundingMode.HALF_UP);

        BigDecimal minDownPayment = baseAmount
                .multiply(plan.minDownPaymentPct())
                .divide(HUNDRED, 2, RoundingMode.HALF_UP);

        BigDecimal financedAmount = baseAmount.subtract(safeDownPayment).max(BigDecimal.ZERO)
                .setScale(2, RoundingMode.HALF_UP);

        BigDecimal monthlyInstallment = computeFrenchInstallment(
                financedAmount,
                plan.annualNominalRatePct(),
                plan.installments()
        );

        // Si el patentamiento NO se financia, el cliente lo paga en mano junto al anticipo al retirar
        BigDecimal totalCashUpfront = includeRegistrationInFinancing
                ? safeDownPayment
                : safeDownPayment.add(costs.totalRegistrationAndFormsArs()).setScale(2, RoundingMode.HALF_UP);

        BigDecimal totalPayable = totalCashUpfront.add(
                monthlyInstallment.multiply(BigDecimal.valueOf(plan.installments()))
        ).setScale(2, RoundingMode.HALF_UP);

        BigDecimal installmentToIncomePct = null;
        BigDecimal suggestedDownPayment = minDownPayment;
        FinancingEligibility eligibility;
        String recommendation;

        if (safeDownPayment.compareTo(minDownPayment) < 0) {
            eligibility = FinancingEligibility.INSUFFICIENT_DOWN_PAYMENT;
            recommendation = "El anticipo mínimo requerido para este plan es $" + minDownPayment
                    + " (gastos de patentamiento y formularios: $" + costs.totalRegistrationAndFormsArs() + ").";
        } else if (netSalaryArs == null || netSalaryArs.compareTo(BigDecimal.ZERO) <= 0) {
            eligibility = FinancingEligibility.SALARY_NOT_PROVIDED;
            recommendation = "Cuota calculada. Total en mano al retirar: $" + totalCashUpfront
                    + ". Solicitá boleta de sueldo para validar afectación de ingresos.";
        } else {
            installmentToIncomePct = monthlyInstallment
                    .multiply(HUNDRED)
                    .divide(netSalaryArs, 2, RoundingMode.HALF_UP);

            if (installmentToIncomePct.compareTo(plan.maxInstallmentToIncomePct()) <= 0) {
                eligibility = FinancingEligibility.APPROVED;
                recommendation = "Pre-aprobable: la cuota representa el " + installmentToIncomePct
                        + "% del sueldo neto (límite " + plan.maxInstallmentToIncomePct()
                        + "%). Total en mano al retirar (anticipo"
                        + (includeRegistrationInFinancing ? ", patentamiento financiado" : " + patentamiento y formularios")
                        + "): $" + totalCashUpfront + ".";
            } else {
                eligibility = FinancingEligibility.NEEDS_HIGHER_DOWN_PAYMENT;
                BigDecimal maxAllowedInstallment = netSalaryArs
                        .multiply(plan.maxInstallmentToIncomePct())
                        .divide(HUNDRED, 2, RoundingMode.HALF_UP);
                BigDecimal maxFinanced = maxFinancedPrincipal(
                        maxAllowedInstallment,
                        plan.annualNominalRatePct(),
                        plan.installments()
                );
                suggestedDownPayment = baseAmount.subtract(maxFinanced).max(minDownPayment)
                        .setScale(2, RoundingMode.HALF_UP);
                recommendation = "La cuota supera el " + plan.maxInstallmentToIncomePct()
                        + "% del sueldo neto. Con un anticipo de $" + suggestedDownPayment + " quedaría aprobable.";
            }
        }

        return new FinancingQuote(
                bike.id(),
                bike.brand() + " " + bike.model() + " (" + bike.year() + ")",
                costs.listPriceArs(),
                costs.registrationFeeArs(),
                costs.formsAndPrepFeeArs(),
                costs.onRoadPriceArs(),
                includeRegistrationInFinancing,
                plan.id(),
                plan.name(),
                plan.installments(),
                plan.annualNominalRatePct(),
                safeDownPayment,
                totalCashUpfront,
                financedAmount,
                monthlyInstallment,
                totalPayable,
                netSalaryArs,
                installmentToIncomePct,
                eligibility,
                suggestedDownPayment,
                recommendation
        );
    }

    private static BigDecimal computeFrenchInstallment(
            BigDecimal principal,
            BigDecimal annualRatePct,
            int months
    ) {
        if (principal.compareTo(BigDecimal.ZERO) <= 0) {
            return BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        }
        if (annualRatePct.compareTo(BigDecimal.ZERO) == 0) {
            return principal.divide(BigDecimal.valueOf(months), 2, RoundingMode.HALF_UP);
        }
        BigDecimal monthlyRate = annualRatePct.divide(HUNDRED, MC).divide(TWELVE, MC);
        BigDecimal onePlusR = BigDecimal.ONE.add(monthlyRate, MC);
        BigDecimal factor = onePlusR.pow(months, MC);
        BigDecimal numerator = principal.multiply(monthlyRate, MC).multiply(factor, MC);
        BigDecimal denominator = factor.subtract(BigDecimal.ONE, MC);
        return numerator.divide(denominator, 2, RoundingMode.HALF_UP);
    }

    private static BigDecimal maxFinancedPrincipal(
            BigDecimal maxInstallment,
            BigDecimal annualRatePct,
            int months
    ) {
        if (annualRatePct.compareTo(BigDecimal.ZERO) == 0) {
            return maxInstallment.multiply(BigDecimal.valueOf(months));
        }
        BigDecimal monthlyRate = annualRatePct.divide(HUNDRED, MC).divide(TWELVE, MC);
        BigDecimal onePlusR = BigDecimal.ONE.add(monthlyRate, MC);
        BigDecimal factor = onePlusR.pow(months, MC);
        BigDecimal numerator = maxInstallment.multiply(factor.subtract(BigDecimal.ONE, MC), MC);
        BigDecimal denominator = monthlyRate.multiply(factor, MC);
        return numerator.divide(denominator, 2, RoundingMode.HALF_UP);
    }
}
