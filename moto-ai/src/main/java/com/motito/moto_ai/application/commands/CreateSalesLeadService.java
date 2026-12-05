package com.motito.moto_ai.application.commands;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.Year;
import java.util.Optional;
import java.util.UUID;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.transaction.support.TransactionTemplate;

import com.motito.moto_ai.domain.exceptions.FinancingPlanNotFoundException;
import com.motito.moto_ai.domain.exceptions.MotorbikeNotFoundException;
import com.motito.moto_ai.domain.models.FinancingCalculator;
import com.motito.moto_ai.domain.models.FinancingPlan;
import com.motito.moto_ai.domain.models.FinancingQuote;
import com.motito.moto_ai.domain.models.Motorbike;
import com.motito.moto_ai.domain.models.OnRoadCosts;
import com.motito.moto_ai.domain.models.SalesLead;
import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;
import com.motito.moto_ai.domain.ports.FinancingPlanRepositoryPort;
import com.motito.moto_ai.domain.ports.MotorbikeRepositoryPort;
import com.motito.moto_ai.domain.ports.SalesLeadRepositoryPort;

/**
 * Crea un anuncio de venta (Human-in-the-Loop) con:
 * 1) Idempotencia estricta por `idempotencyKey` (chequeo previo + constraint UNIQUE en DB).
 * 2) Protección contra condiciones de carrera en el stock mediante PESSIMISTIC_WRITE (SELECT FOR UPDATE).
 */
public class CreateSalesLeadService implements CreateSalesLeadUseCase {

    private final MotorbikeRepositoryPort motorbikeRepository;
    private final FinancingPlanRepositoryPort planRepository;
    private final SalesLeadRepositoryPort salesLeadRepository;
    private final TransactionTemplate transactionTemplate;

    public CreateSalesLeadService(
            MotorbikeRepositoryPort motorbikeRepository,
            FinancingPlanRepositoryPort planRepository,
            SalesLeadRepositoryPort salesLeadRepository,
            TransactionTemplate transactionTemplate
    ) {
        this.motorbikeRepository = motorbikeRepository;
        this.planRepository = planRepository;
        this.salesLeadRepository = salesLeadRepository;
        this.transactionTemplate = transactionTemplate;
    }

    @Override
    public SalesLead execute(CreateSalesLeadCommand command) {
        // Fast-path idempotente (sin abrir lock si ya fue procesado antes)
        Optional<SalesLead> existing = salesLeadRepository.findByIdempotencyKey(command.idempotencyKey());
        if (existing.isPresent()) {
            return existing.get();
        }

        try {
            return transactionTemplate.execute(status -> createInTransaction(command));
        } catch (DataIntegrityViolationException duplicateRace) {
            // Si 2 threads con la MISMA idempotencyKey entraron al mismo milisegundo,
            // el UNIQUE de Postgres frena al segundo, hace rollback de su reserva de stock
            // y acá devolvemos el registro ya confirmado por el primer thread.
            return salesLeadRepository.findByIdempotencyKey(command.idempotencyKey())
                    .orElseThrow(() -> duplicateRace);
        }
    }

    private SalesLead createInTransaction(CreateSalesLeadCommand command) {
        // Re-check dentro de la transacción
        Optional<SalesLead> existing = salesLeadRepository.findByIdempotencyKey(command.idempotencyKey());
        if (existing.isPresent()) {
            return existing.get();
        }

        // Bloqueo pesimista (SELECT ... FOR UPDATE) sobre la fila de la moto:
        // serializa reservas simultáneas para impedir sobreventa (stock < 0).
        Motorbike bike = motorbikeRepository.findByIdForUpdate(command.motorbikeId())
                .orElseThrow(() -> new MotorbikeNotFoundException(command.motorbikeId()));

        OnRoadCosts onRoadCosts = OnRoadCosts.fromListPrice(bike.priceArs());

        Long planId = null;
        String planName = "Contado";
        Integer installments = command.installments();
        BigDecimal downPayment = command.downPaymentArs();
        BigDecimal totalCashUpfront = onRoadCosts.onRoadPriceArs();
        BigDecimal monthlyInstallment = null;

        if (installments != null && installments > 0) {
            var type = command.resolvedFinancingType();
            FinancingPlan plan = planRepository.findActiveByFinancingTypeAndInstallments(type, installments)
                    .orElseThrow(() -> new FinancingPlanNotFoundException(type, installments));
            FinancingQuote quote = FinancingCalculator.calculate(
                    bike,
                    plan,
                    command.downPaymentArs(),
                    command.netSalaryArs(),
                    command.includeRegistrationInFinancing()
            );
            planId = plan.id();
            planName = plan.name();
            downPayment = quote.downPaymentArs();
            totalCashUpfront = quote.totalCashUpfrontArs();
            monthlyInstallment = quote.monthlyInstallmentArs();
        }

        boolean stockReserved = false;
        if (command.customerAccepted()) {
            Motorbike updatedBike = bike.reserveOneUnit();
            motorbikeRepository.save(updatedBike);
            stockReserved = true;
        }

        String code = "VTA-" + Year.now().getValue() + "-"
                + UUID.randomUUID().toString().substring(0, 6).toUpperCase();

        SalesLead lead = new SalesLead(
                null,
                code,
                command.idempotencyKey(),
                command.chatId(),
                bike.id(),
                bike.brand() + " " + bike.model() + " (" + bike.year() + ")",
                planId,
                planName,
                installments,
                onRoadCosts.listPriceArs(),
                onRoadCosts.totalRegistrationAndFormsArs(),
                onRoadCosts.onRoadPriceArs(),
                command.includeRegistrationInFinancing(),
                downPayment,
                totalCashUpfront,
                monthlyInstallment,
                command.netSalaryArs(),
                command.customerAccepted(),
                stockReserved,
                command.customerName(),
                command.customerContact(),
                command.documentS3Url(),
                command.observations(),
                SalesLeadStatus.PENDING_HUMAN_REVIEW,
                null,
                null,
                Instant.now(),
                null
        );

        return salesLeadRepository.save(lead);
    }
}
