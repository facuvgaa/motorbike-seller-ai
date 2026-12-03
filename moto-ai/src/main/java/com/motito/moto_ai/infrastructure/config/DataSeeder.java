package com.motito.moto_ai.infrastructure.config;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.boot.CommandLineRunner;
import org.springframework.stereotype.Component;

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
                            .category("CUB").priceArs(new BigDecimal("1980000.00")).stock(6).active(true).build()
            ));
        }

        if (planRepository.count() == 0) {
            planRepository.saveAll(List.of(
                    FinancingPlanEntity.builder().name("Plan 6 cuotas tasa promocional").installments(6)
                            .annualNominalRatePct(new BigDecimal("24.00"))
                            .minDownPaymentPct(new BigDecimal("20.00"))
                            .maxInstallmentToIncomePct(new BigDecimal("30.00")).active(true).build(),
                    FinancingPlanEntity.builder().name("Plan 12 cuotas fijas").installments(12)
                            .annualNominalRatePct(new BigDecimal("36.00"))
                            .minDownPaymentPct(new BigDecimal("20.00"))
                            .maxInstallmentToIncomePct(new BigDecimal("30.00")).active(true).build(),
                    FinancingPlanEntity.builder().name("Plan 18 cuotas fijas").installments(18)
                            .annualNominalRatePct(new BigDecimal("42.00"))
                            .minDownPaymentPct(new BigDecimal("25.00"))
                            .maxInstallmentToIncomePct(new BigDecimal("30.00")).active(true).build(),
                    FinancingPlanEntity.builder().name("Plan 24 cuotas extendido").installments(24)
                            .annualNominalRatePct(new BigDecimal("48.00"))
                            .minDownPaymentPct(new BigDecimal("25.00"))
                            .maxInstallmentToIncomePct(new BigDecimal("30.00")).active(true).build()
            ));
        }
    }
}
