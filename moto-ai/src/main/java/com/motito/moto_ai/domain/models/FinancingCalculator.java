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

        BigDecimal minDownPayment = baseAmount
                .multiply(plan.minDownPaymentPct())
                .divide(HUNDRED, 2, RoundingMode.HALF_UP);

        // Si el cliente no informó anticipo (null), cotizamos automáticamente con el mínimo del plan
        // (0 en tarjeta de crédito, 20%/25% en financiación propia) para que el LLM no invente montos.
        BigDecimal safeDownPayment = downPaymentArs == null
                ? minDownPayment
                : downPaymentArs.max(BigDecimal.ZERO).setScale(2, RoundingMode.HALF_UP);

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
            recommendation = "El anticipo mínimo requerido para este plan de financiación propia es $" + minDownPayment
                    + " (gastos de patentamiento y formularios: $" + costs.totalRegistrationAndFormsArs() + ").";
        } else if (!plan.requiresSalaryProof()) {
            // Tarjeta de crédito: sin anticipo obligatorio y sin recibo de sueldo (sujeto a límite de la tarjeta)
            eligibility = FinancingEligibility.APPROVED;
            recommendation = "Plan con tarjeta de crédito (sin anticipo obligatorio y sin boleta de sueldo; "
                    + "sujeto al límite disponible de la tarjeta). Total en mano al retirar ("
                    + (includeRegistrationInFinancing
                            ? "patentamiento incluido en la tarjeta"
                            : "patentamiento y formularios")
                    + "): $" + totalCashUpfront + ".";
        } else if (netSalaryArs == null || netSalaryArs.compareTo(BigDecimal.ZERO) <= 0) {
            eligibility = FinancingEligibility.SALARY_NOT_PROVIDED;
            recommendation = "Cuota de financiación propia calculada. Total en mano al retirar: $" + totalCashUpfront
                    + ". Solicitá recibo de sueldo para enviarlo a evaluación de la agencia.";
        } else {
            installmentToIncomePct = monthlyInstallment
                    .multiply(HUNDRED)
                    .divide(netSalaryArs, 2, RoundingMode.HALF_UP);
            eligibility = FinancingEligibility.APPROVED;
            recommendation = "Listo para evaluar por la agencia con recibo de sueldo adjunto. "
                    + "Total en mano al retirar (anticipo"
                    + (includeRegistrationInFinancing ? ", patentamiento financiado" : " + patentamiento y formularios")
                    + "): $" + totalCashUpfront + ".";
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
                plan.financingType(),
                plan.requiresSalaryProof(),
                plan.installments(),
                plan.annualNominalRatePct(),
                safeDownPayment,
                totalCashUpfront,
                financedAmount,
                monthlyInstallment,
                totalPayable,
                plan.requiresSalaryProof() ? netSalaryArs : null,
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
