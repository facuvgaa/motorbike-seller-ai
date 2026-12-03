package com.motito.moto_ai.infrastructure.adapters.out.persistence.entity;

import java.math.BigDecimal;
import java.time.Instant;

import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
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
@Table(name = "sales_leads")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class SalesLeadEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 40)
    private String code;

    @Column(name = "idempotency_key", nullable = false, unique = true, length = 120)
    private String idempotencyKey;

    @Column(name = "chat_id", nullable = false, length = 100)
    private String chatId;

    @Column(name = "motorbike_id", nullable = false)
    private Long motorbikeId;

    @Column(name = "motorbike_label", nullable = false, length = 200)
    private String motorbikeLabel;

    @Column(name = "financing_plan_id")
    private Long financingPlanId;

    @Column(name = "financing_plan_name", length = 100)
    private String financingPlanName;

    private Integer installments;

    @Column(name = "list_price_ars", nullable = false, precision = 14, scale = 2)
    private BigDecimal listPriceArs;

    @Column(name = "registration_total_ars", precision = 14, scale = 2)
    private BigDecimal registrationTotalArs;

    @Column(name = "on_road_price_ars", precision = 14, scale = 2)
    private BigDecimal onRoadPriceArs;

    @Column(name = "include_registration_in_financing")
    private Boolean includeRegistrationInFinancing;

    @Column(name = "down_payment_ars", precision = 14, scale = 2)
    private BigDecimal downPaymentArs;

    @Column(name = "total_cash_upfront_ars", precision = 14, scale = 2)
    private BigDecimal totalCashUpfrontArs;

    @Column(name = "monthly_installment_ars", precision = 14, scale = 2)
    private BigDecimal monthlyInstallmentArs;

    @Column(name = "net_salary_ars", precision = 14, scale = 2)
    private BigDecimal netSalaryArs;

    @Column(name = "customer_accepted", nullable = false)
    private boolean customerAccepted;

    @Column(name = "stock_reserved", nullable = false)
    private boolean stockReserved;

    @Column(name = "customer_name", length = 150)
    private String customerName;

    @Column(name = "customer_contact", length = 150)
    private String customerContact;

    @Column(name = "document_s3_url", length = 500)
    private String documentS3Url;

    @Column(length = 1000)
    private String observations;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 40)
    private SalesLeadStatus status;

    @Column(name = "reviewed_by", length = 120)
    private String reviewedBy;

    @Column(name = "human_notes", length = 1000)
    private String humanNotes;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "reviewed_at")
    private Instant reviewedAt;
}
