package com.motito.moto_ai;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

import com.motito.moto_ai.domain.models.FinancingCalculator;
import com.motito.moto_ai.domain.models.FinancingPlan;
import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;
import com.motito.moto_ai.domain.models.FinancingQuote;
import com.motito.moto_ai.domain.models.FinancingQuote.FinancingEligibility;
import com.motito.moto_ai.domain.models.Motorbike;

class FinancingCalculatorTest {

    private final Motorbike wave = new Motorbike(
            1L, "Honda", "Wave 110S", 110, 2026, "CUB",
            new BigDecimal("2950000.00"), 5, true
    );

    private final FinancingPlan plan12 = new FinancingPlan(
            1L, "Financiación Agencia - 12 cuotas fijas", FinancingType.AGENCY_FINANCING, 12,
            new BigDecimal("36.00"),
            new BigDecimal("20.00"),
            new BigDecimal("30.00"),
            true,
            true
    );

    private final FinancingPlan cardPlan12 = new FinancingPlan(
            2L, "Tarjeta de Crédito - 12 cuotas fijas", FinancingType.CREDIT_CARD, 12,
            new BigDecimal("32.00"),
            new BigDecimal("0.00"),
            new BigDecimal("100.00"),
            false,
            true
    );

    @Test
    void approvesWhenInstallmentIsWithin30PercentOfNetSalary() {
        FinancingQuote quote = FinancingCalculator.calculate(
                wave, plan12, new BigDecimal("600000.00"), new BigDecimal("1727750.99")
        );

        assertThat(quote.eligibility()).isEqualTo(FinancingEligibility.APPROVED);
        assertThat(quote.installmentToIncomePct()).isLessThanOrEqualTo(new BigDecimal("30.00"));
        assertThat(quote.monthlyInstallmentArs()).isGreaterThan(BigDecimal.ZERO);
    }

    @Test
    void flagsInsufficientDownPayment() {
        FinancingQuote quote = FinancingCalculator.calculate(
                wave, plan12, new BigDecimal("100000.00"), new BigDecimal("1727750.99")
        );

        assertThat(quote.eligibility()).isEqualTo(FinancingEligibility.INSUFFICIENT_DOWN_PAYMENT);
        assertThat(quote.suggestedMinDownPaymentArs()).isEqualByComparingTo("590000.00");
    }

    @Test
    void approvesAgencyFinancingWithAnyVerifiedSalaryWithout30PercentCap() {
        FinancingQuote quote = FinancingCalculator.calculate(
                wave, plan12, new BigDecimal("600000.00"), new BigDecimal("500000.00")
        );

        assertThat(quote.eligibility()).isEqualTo(FinancingEligibility.APPROVED);
        assertThat(quote.monthlyInstallmentArs()).isGreaterThan(BigDecimal.ZERO);
    }

    @Test
    void handlesMissingNetSalaryGracefully() {
        FinancingQuote quote = FinancingCalculator.calculate(
                wave, plan12, new BigDecimal("700000.00"), null
        );

        assertThat(quote.eligibility()).isEqualTo(FinancingEligibility.SALARY_NOT_PROVIDED);
        assertThat(quote.installmentToIncomePct()).isNull();
    }

    @Test
    void calculatesOnRoadRegistrationCostsPaidUpfrontByDefault() {
        FinancingQuote quote = FinancingCalculator.calculate(
                wave, plan12, new BigDecimal("600000.00"), new BigDecimal("1727750.99"), false
        );

        // 6.5% de 2.950.000 = 191.750 (> piso 150.000) + 95.000 formularios = 286.750
        assertThat(quote.registrationFeeArs()).isEqualByComparingTo("191750.00");
        assertThat(quote.formsAndPrepFeeArs()).isEqualByComparingTo("95000.00");
        assertThat(quote.onRoadPriceArs()).isEqualByComparingTo("3236750.00");
        // En mano al retirar: anticipo (600.000) + patentamiento y formularios (286.750)
        assertThat(quote.totalCashUpfrontArs()).isEqualByComparingTo("886750.00");
        assertThat(quote.financedAmountArs()).isEqualByComparingTo("2350000.00");
    }

    @Test
    void allowsIncludingRegistrationInFinancingForKeyInHand() {
        FinancingQuote quote = FinancingCalculator.calculate(
                wave, plan12, new BigDecimal("700000.00"), new BigDecimal("1727750.99"), true
        );

        assertThat(quote.includeRegistrationInFinancing()).isTrue();
        // En mano al retirar solo paga el anticipo; el resto del precio puesto en calle se financia
        assertThat(quote.totalCashUpfrontArs()).isEqualByComparingTo("700000.00");
        assertThat(quote.financedAmountArs()).isEqualByComparingTo("2536750.00");
        assertThat(quote.eligibility()).isEqualTo(FinancingEligibility.APPROVED);
    }

    @Test
    void creditCardAllowsZeroDownPaymentAndDoesNotRequireSalaryProof() {
        FinancingQuote quote = FinancingCalculator.calculate(
                wave, cardPlan12, BigDecimal.ZERO, null, true
        );

        assertThat(quote.financingType()).isEqualTo(FinancingType.CREDIT_CARD);
        assertThat(quote.requiresSalaryProof()).isFalse();
        assertThat(quote.eligibility()).isEqualTo(FinancingEligibility.APPROVED);
        assertThat(quote.downPaymentArs()).isEqualByComparingTo("0.00");
        assertThat(quote.totalCashUpfrontArs()).isEqualByComparingTo("0.00");
        assertThat(quote.financedAmountArs()).isEqualByComparingTo("3236750.00");
        assertThat(quote.installmentToIncomePct()).isNull();
    }

    @Test
    void defaultsToMinimumDownPaymentWhenCustomerDidNotSpecifyOne() {
        FinancingQuote quote = FinancingCalculator.calculate(
                wave, plan12, null, new BigDecimal("1727750.99"), true
        );

        assertThat(quote.eligibility()).isEqualTo(FinancingEligibility.APPROVED);
        assertThat(quote.downPaymentArs()).isEqualByComparingTo("647350.00");
    }
}
