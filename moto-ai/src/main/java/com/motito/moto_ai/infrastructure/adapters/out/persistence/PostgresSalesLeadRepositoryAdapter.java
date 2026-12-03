package com.motito.moto_ai.infrastructure.adapters.out.persistence;

import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Component;

import com.motito.moto_ai.domain.models.SalesLead;
import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;
import com.motito.moto_ai.domain.ports.SalesLeadRepositoryPort;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.entity.SalesLeadEntity;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.repository.SpringDataSalesLeadRepository;

@Component
public class PostgresSalesLeadRepositoryAdapter implements SalesLeadRepositoryPort {

    private final SpringDataSalesLeadRepository repository;

    public PostgresSalesLeadRepositoryAdapter(SpringDataSalesLeadRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<SalesLead> findByIdempotencyKey(String idempotencyKey) {
        return repository.findByIdempotencyKey(idempotencyKey).map(this::toDomain);
    }

    @Override
    public Optional<SalesLead> findByCode(String code) {
        return repository.findByCode(code).map(this::toDomain);
    }

    @Override
    public Optional<SalesLead> findByCodeForUpdate(String code) {
        return repository.findByCodeForUpdate(code).map(this::toDomain);
    }

    @Override
    public List<SalesLead> findByStatus(SalesLeadStatus status) {
        return repository.findByStatusOrderByCreatedAtDesc(status).stream()
                .map(this::toDomain)
                .toList();
    }

    @Override
    public List<SalesLead> findAll() {
        return repository.findAllByOrderByCreatedAtDesc().stream()
                .map(this::toDomain)
                .toList();
    }

    @Override
    public SalesLead save(SalesLead lead) {
        SalesLeadEntity entity = lead.id() != null
                ? repository.findById(lead.id()).orElseGet(SalesLeadEntity::new)
                : new SalesLeadEntity();

        entity.setCode(lead.code());
        entity.setIdempotencyKey(lead.idempotencyKey());
        entity.setChatId(lead.chatId());
        entity.setMotorbikeId(lead.motorbikeId());
        entity.setMotorbikeLabel(lead.motorbikeLabel());
        entity.setFinancingPlanId(lead.financingPlanId());
        entity.setFinancingPlanName(lead.financingPlanName());
        entity.setInstallments(lead.installments());
        entity.setListPriceArs(lead.listPriceArs());
        entity.setRegistrationTotalArs(lead.registrationTotalArs());
        entity.setOnRoadPriceArs(lead.onRoadPriceArs());
        entity.setIncludeRegistrationInFinancing(lead.includeRegistrationInFinancing());
        entity.setDownPaymentArs(lead.downPaymentArs());
        entity.setTotalCashUpfrontArs(lead.totalCashUpfrontArs());
        entity.setMonthlyInstallmentArs(lead.monthlyInstallmentArs());
        entity.setNetSalaryArs(lead.netSalaryArs());
        entity.setCustomerAccepted(lead.customerAccepted());
        entity.setStockReserved(lead.stockReserved());
        entity.setCustomerName(lead.customerName());
        entity.setCustomerContact(lead.customerContact());
        entity.setDocumentS3Url(lead.documentS3Url());
        entity.setObservations(lead.observations());
        entity.setStatus(lead.status());
        entity.setReviewedBy(lead.reviewedBy());
        entity.setHumanNotes(lead.humanNotes());
        entity.setCreatedAt(lead.createdAt());
        entity.setReviewedAt(lead.reviewedAt());

        return toDomain(repository.saveAndFlush(entity));
    }

    private SalesLead toDomain(SalesLeadEntity e) {
        return new SalesLead(
                e.getId(),
                e.getCode(),
                e.getIdempotencyKey(),
                e.getChatId(),
                e.getMotorbikeId(),
                e.getMotorbikeLabel(),
                e.getFinancingPlanId(),
                e.getFinancingPlanName(),
                e.getInstallments(),
                e.getListPriceArs(),
                e.getRegistrationTotalArs(),
                e.getOnRoadPriceArs(),
                Boolean.TRUE.equals(e.getIncludeRegistrationInFinancing()),
                e.getDownPaymentArs(),
                e.getTotalCashUpfrontArs(),
                e.getMonthlyInstallmentArs(),
                e.getNetSalaryArs(),
                e.isCustomerAccepted(),
                e.isStockReserved(),
                e.getCustomerName(),
                e.getCustomerContact(),
                e.getDocumentS3Url(),
                e.getObservations(),
                e.getStatus(),
                e.getReviewedBy(),
                e.getHumanNotes(),
                e.getCreatedAt(),
                e.getReviewedAt()
        );
    }
}
