package com.motito.moto_ai.infrastructure.config;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.boot.CommandLineRunner;
import org.springframework.stereotype.Component;

import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.entity.FinancingPlanEntity;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.entity.MotorbikeEntity;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.repository.SpringDataFinancingPlanRepository;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.repository.SpringDataMotorbikeRepository;

@Component
public class DataSeeder implements CommandLineRunner {

    private final SpringDataMotorbikeRepository motorbikeRepository;
    private final SpringDataFinancingPlanRepository planRepository;

    public DataSeeder(
            SpringDataMotorbikeRepository motorbikeRepository,
            SpringDataFinancingPlanRepository planRepository
    ) {
        this.motorbikeRepository = motorbikeRepository;
        this.planRepository = planRepository;
    }

    @Override
    public void run(String... args) {
        if (motorbikeRepository.count() == 0) {
            motorbikeRepository.saveAll(List.of(
                    MotorbikeEntity.builder().brand("Honda").model("Wave 110S").displacementCc(110).year(2026)
                            .category("CUB").priceArs(new BigDecimal("2950000.00")).stock(5).active(true).build(),
                    MotorbikeEntity.builder().brand("Honda").model("CB 125F Twister").displacementCc(125).year(2026)
                            .category("STREET").priceArs(new BigDecimal("4100000.00")).stock(4).active(true).build(),
                    MotorbikeEntity.builder().brand("Honda").model("XR 250 Tornado").displacementCc(250).year(2026)
                            .category("ON_OFF").priceArs(new BigDecimal("8600000.00")).stock(2).active(true).build(),
                    MotorbikeEntity.builder().brand("Yamaha").model("FZ-S FI V3").displacementCc(150).year(2026)
                            .category("STREET").priceArs(new BigDecimal("5200000.00")).stock(3).active(true).build(),
                    MotorbikeEntity.builder().brand("Bajaj").model("Rouser NS 200").displacementCc(200).year(2026)
                            .category("NAKED").priceArs(new BigDecimal("5850000.00")).stock(3).active(true).build(),
                    MotorbikeEntity.builder().brand("Zanella").model("ZB 110 RT").displacementCc(110).year(2026)
                            .category("CUB").priceArs(new BigDecimal("1980000.00")).stock(6).active(true).build(),
                    MotorbikeEntity.builder().brand("Motomel").model("Skua 150").displacementCc(150).year(2026)
                            .category("ON_OFF").priceArs(new BigDecimal("2800000.00")).stock(5).active(true).build()
            ));
        }

        List<FinancingPlanEntity> defaultPlans = List.of(
                // Tarjeta de crédito: sin anticipo obligatorio (0%) ni boleta de sueldo
                FinancingPlanEntity.builder()
                        .name("Tarjeta de Crédito - 3 cuotas sin interés")
                        .financingType(FinancingType.CREDIT_CARD)
                        .installments(3)
                        .annualNominalRatePct(new BigDecimal("0.00"))
                        .minDownPaymentPct(new BigDecimal("0.00"))
                        .maxInstallmentToIncomePct(new BigDecimal("100.00"))
                        .requiresSalaryProof(false)
                        .active(true).build(),
                FinancingPlanEntity.builder()
                        .name("Tarjeta de Crédito - 6 cuotas fijas")
                        .financingType(FinancingType.CREDIT_CARD)
                        .installments(6)
                        .annualNominalRatePct(new BigDecimal("18.00"))
                        .minDownPaymentPct(new BigDecimal("0.00"))
                        .maxInstallmentToIncomePct(new BigDecimal("100.00"))
                        .requiresSalaryProof(false)
                        .active(true).build(),
                FinancingPlanEntity.builder()
                        .name("Tarjeta de Crédito - 12 cuotas fijas")
                        .financingType(FinancingType.CREDIT_CARD)
                        .installments(12)
                        .annualNominalRatePct(new BigDecimal("32.00"))
                        .minDownPaymentPct(new BigDecimal("0.00"))
                        .maxInstallmentToIncomePct(new BigDecimal("100.00"))
                        .requiresSalaryProof(false)
                        .active(true).build(),
                FinancingPlanEntity.builder()
                        .name("Tarjeta de Crédito - 18 cuotas fijas")
                        .financingType(FinancingType.CREDIT_CARD)
                        .installments(18)
                        .annualNominalRatePct(new BigDecimal("42.00"))
                        .minDownPaymentPct(new BigDecimal("0.00"))
                        .maxInstallmentToIncomePct(new BigDecimal("100.00"))
                        .requiresSalaryProof(false)
                        .active(true).build(),

                // Financiación propia de la agencia: requiere recibo de sueldo (límite 30%) y anticipo mínimo
                FinancingPlanEntity.builder()
                        .name("Financiación Agencia - 6 cuotas tasa promocional")
                        .financingType(FinancingType.AGENCY_FINANCING)
                        .installments(6)
                        .annualNominalRatePct(new BigDecimal("24.00"))
                        .minDownPaymentPct(new BigDecimal("20.00"))
                        .maxInstallmentToIncomePct(new BigDecimal("30.00"))
                        .requiresSalaryProof(true)
                        .active(true).build(),
                FinancingPlanEntity.builder()
                        .name("Financiación Agencia - 12 cuotas fijas")
                        .financingType(FinancingType.AGENCY_FINANCING)
                        .installments(12)
                        .annualNominalRatePct(new BigDecimal("36.00"))
                        .minDownPaymentPct(new BigDecimal("20.00"))
                        .maxInstallmentToIncomePct(new BigDecimal("30.00"))
                        .requiresSalaryProof(true)
                        .active(true).build(),
                FinancingPlanEntity.builder()
                        .name("Financiación Agencia - 18 cuotas fijas")
                        .financingType(FinancingType.AGENCY_FINANCING)
                        .installments(18)
                        .annualNominalRatePct(new BigDecimal("42.00"))
                        .minDownPaymentPct(new BigDecimal("25.00"))
                        .maxInstallmentToIncomePct(new BigDecimal("30.00"))
                        .requiresSalaryProof(true)
                        .active(true).build(),
                FinancingPlanEntity.builder()
                        .name("Financiación Agencia - 24 cuotas extendido")
                        .financingType(FinancingType.AGENCY_FINANCING)
                        .installments(24)
                        .annualNominalRatePct(new BigDecimal("48.00"))
                        .minDownPaymentPct(new BigDecimal("25.00"))
                        .maxInstallmentToIncomePct(new BigDecimal("30.00"))
                        .requiresSalaryProof(true)
                        .active(true).build()
        );

        for (FinancingPlanEntity plan : defaultPlans) {
            if (!planRepository.existsByFinancingTypeAndInstallments(plan.getFinancingType(), plan.getInstallments())) {
                planRepository.save(plan);
            }
        }
    }
}
