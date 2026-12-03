package com.motito.moto_ai.application.commands;

import java.time.Instant;

import org.springframework.transaction.support.TransactionTemplate;

import com.motito.moto_ai.application.commands.ReviewSalesLeadCommand.Decision;
import com.motito.moto_ai.domain.exceptions.InvalidLeadStateException;
import com.motito.moto_ai.domain.exceptions.MotorbikeNotFoundException;
import com.motito.moto_ai.domain.exceptions.SalesLeadNotFoundException;
import com.motito.moto_ai.domain.models.Motorbike;
import com.motito.moto_ai.domain.models.SalesLead;
import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;
import com.motito.moto_ai.domain.ports.MotorbikeRepositoryPort;
import com.motito.moto_ai.domain.ports.SalesLeadRepositoryPort;

/**
 * Decisión Human-in-the-Loop del vendedor humano (aprobar o rechazar la oportunidad).
 * Usa bloqueo pesimista sobre el anuncio y, si se rechaza un lead con stock reservado,
 * devuelve automáticamente +1 unidad al stock de forma atómica.
 */
public class ReviewSalesLeadService implements ReviewSalesLeadUseCase {

    private final SalesLeadRepositoryPort salesLeadRepository;
    private final MotorbikeRepositoryPort motorbikeRepository;
    private final TransactionTemplate transactionTemplate;

    public ReviewSalesLeadService(
            SalesLeadRepositoryPort salesLeadRepository,
            MotorbikeRepositoryPort motorbikeRepository,
            TransactionTemplate transactionTemplate
    ) {
        this.salesLeadRepository = salesLeadRepository;
        this.motorbikeRepository = motorbikeRepository;
        this.transactionTemplate = transactionTemplate;
    }

    @Override
    public SalesLead execute(ReviewSalesLeadCommand command) {
        return transactionTemplate.execute(status -> {
            SalesLead lead = salesLeadRepository.findByCodeForUpdate(command.code())
                    .orElseThrow(() -> new SalesLeadNotFoundException(command.code()));

            if (lead.status() != SalesLeadStatus.PENDING_HUMAN_REVIEW) {
                throw new InvalidLeadStateException(
                        "El anuncio " + lead.code() + " ya fue resuelto con estado " + lead.status()
                );
            }

            boolean stockStillReserved = lead.stockReserved();
            SalesLeadStatus newStatus;

            if (command.decision() == Decision.APPROVE) {
                newStatus = SalesLeadStatus.APPROVED_BY_HUMAN;
            } else {
                newStatus = SalesLeadStatus.REJECTED_BY_HUMAN;
                if (lead.stockReserved()) {
                    Motorbike bike = motorbikeRepository.findByIdForUpdate(lead.motorbikeId())
                            .orElseThrow(() -> new MotorbikeNotFoundException(lead.motorbikeId()));
                    motorbikeRepository.save(bike.releaseOneUnit());
                    stockStillReserved = false;
                }
            }

            SalesLead updated = new SalesLead(
                    lead.id(),
                    lead.code(),
                    lead.idempotencyKey(),
                    lead.chatId(),
                    lead.motorbikeId(),
                    lead.motorbikeLabel(),
                    lead.financingPlanId(),
                    lead.financingPlanName(),
                    lead.installments(),
                    lead.listPriceArs(),
                    lead.registrationTotalArs(),
                    lead.onRoadPriceArs(),
                    lead.includeRegistrationInFinancing(),
                    lead.downPaymentArs(),
                    lead.totalCashUpfrontArs(),
                    lead.monthlyInstallmentArs(),
                    lead.netSalaryArs(),
                    lead.customerAccepted(),
                    stockStillReserved,
                    lead.customerName(),
                    lead.customerContact(),
                    lead.documentS3Url(),
                    lead.observations(),
                    newStatus,
                    command.reviewedBy(),
                    command.humanNotes(),
                    lead.createdAt(),
                    Instant.now()
            );

            return salesLeadRepository.save(updated);
        });
    }
}
