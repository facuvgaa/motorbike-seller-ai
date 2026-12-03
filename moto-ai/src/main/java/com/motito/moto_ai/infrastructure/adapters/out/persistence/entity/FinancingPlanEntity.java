package com.motito.moto_ai.infrastructure.adapters.out.persistence.entity;

import java.math.BigDecimal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

@Entity
@Table(name = "financing_plans")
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

    @Column(nullable = false, unique = true)
    private int installments;

    @Column(name = "annual_nominal_rate_pct", nullable = false, precision = 6, scale = 2)
    private BigDecimal annualNominalRatePct;

    @Column(name = "min_down_payment_pct", nullable = false, precision = 5, scale = 2)
    private BigDecimal minDownPaymentPct;

    @Column(name = "max_installment_to_income_pct", nullable = false, precision = 5, scale = 2)
    private BigDecimal maxInstallmentToIncomePct;

    @Column(nullable = false)
    private boolean active;
}
