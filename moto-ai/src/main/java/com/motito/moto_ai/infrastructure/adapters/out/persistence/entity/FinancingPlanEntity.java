package com.motito.moto_ai.infrastructure.adapters.out.persistence.entity;

import java.math.BigDecimal;

import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

@Entity
@Table(
        name = "financing_plans",
        uniqueConstraints = @UniqueConstraint(
                name = "uk_financing_plans_type_installments",
                columnNames = {"financing_type", "installments"}
        )
)
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class FinancingPlanEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 100)
    private String name;

    @Enumerated(EnumType.STRING)
    @Column(name = "financing_type", nullable = false, length = 30)
    private FinancingType financingType;

    @Column(nullable = false)
    private int installments;

    @Column(name = "annual_nominal_rate_pct", nullable = false, precision = 6, scale = 2)
    private BigDecimal annualNominalRatePct;

    @Column(name = "min_down_payment_pct", nullable = false, precision = 5, scale = 2)
    private BigDecimal minDownPaymentPct;

    @Column(name = "max_installment_to_income_pct", nullable = false, precision = 5, scale = 2)
    private BigDecimal maxInstallmentToIncomePct;

    @Column(name = "requires_salary_proof", nullable = false)
    private boolean requiresSalaryProof;

    @Column(nullable = false)
    private boolean active;
}
