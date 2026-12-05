package com.motito.moto_ai;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import com.motito.moto_ai.application.commands.CreateSalesLeadCommand;
import com.motito.moto_ai.application.commands.CreateSalesLeadUseCase;
import com.motito.moto_ai.application.commands.ReviewSalesLeadCommand;
import com.motito.moto_ai.application.commands.ReviewSalesLeadCommand.Decision;
import com.motito.moto_ai.application.commands.ReviewSalesLeadUseCase;
import com.motito.moto_ai.domain.exceptions.InsufficientStockException;
import com.motito.moto_ai.domain.exceptions.InvalidLeadStateException;
import com.motito.moto_ai.domain.models.FinancingPlan.FinancingType;
import com.motito.moto_ai.domain.models.Motorbike;
import com.motito.moto_ai.domain.models.SalesLead;
import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;
import com.motito.moto_ai.domain.ports.MotorbikeRepositoryPort;

@SpringBootTest
@ActiveProfiles("test")
class SalesLeadConcurrencyAndIdempotencyTest {

    @Autowired
    private MotorbikeRepositoryPort motorbikeRepository;

    @Autowired
    private CreateSalesLeadUseCase createSalesLeadUseCase;

    @Autowired
    private ReviewSalesLeadUseCase reviewSalesLeadUseCase;

    @Test
    void concurrentCustomersCannotOversellLastMotorbikeInStock() throws Exception {
        Motorbike lastBike = motorbikeRepository.save(new Motorbike(
                null, "Honda", "XR 250 Tornado Limited", 250, 2026, "ON_OFF",
                new BigDecimal("8600000.00"), 1, true
        ));

        int threads = 10;
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger successes = new AtomicInteger();
        AtomicInteger outOfStockFailures = new AtomicInteger();

        try (ExecutorService pool = Executors.newFixedThreadPool(threads)) {
            List<Future<?>> futures = new ArrayList<>();
            for (int i = 0; i < threads; i++) {
                final int idx = i;
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    try {
                        createSalesLeadUseCase.execute(new CreateSalesLeadCommand(
                                "race-key-" + lastBike.id() + "-" + idx,
                                "chat-" + idx,
                                lastBike.id(),
                                12,
                                FinancingType.AGENCY_FINANCING,
                                new BigDecimal("2000000.00"),
                                new BigDecimal("2500000.00"),
                                false,
                                true,
                                "Cliente " + idx,
                                "+54911000000" + idx,
                                "s3://motobike-vision/uploads/boleta-" + idx + ".pdf",
                                "Reserva concurrente"
                        ));
                        successes.incrementAndGet();
                    } catch (InsufficientStockException e) {
                        outOfStockFailures.incrementAndGet();
                    }
                    return null;
                }));
            }

            ready.await();
            start.countDown();
            for (Future<?> f : futures) {
                f.get();
            }
        }

        Motorbike reloaded = motorbikeRepository.findById(lastBike.id()).orElseThrow();
        assertThat(successes.get()).isEqualTo(1);
        assertThat(outOfStockFailures.get()).isEqualTo(threads - 1);
        assertThat(reloaded.stock()).isZero();
    }

    @Test
    void concurrentRetriesWithSameIdempotencyKeyCreateSingleLeadAndDecrementStockOnce() throws Exception {
        Motorbike bike = motorbikeRepository.save(new Motorbike(
                null, "Yamaha", "FZ-S Idempotency", 150, 2026, "STREET",
                new BigDecimal("5200000.00"), 5, true
        ));

        String sharedKey = "idem-evt-999-" + bike.id();
        int threads = 5;
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);

        List<SalesLead> results = new ArrayList<>();
        try (ExecutorService pool = Executors.newFixedThreadPool(threads)) {
            List<Future<SalesLead>> futures = new ArrayList<>();
            for (int i = 0; i < threads; i++) {
                Callable<SalesLead> task = () -> {
                    ready.countDown();
                    start.await();
                    return createSalesLeadUseCase.execute(new CreateSalesLeadCommand(
                            sharedKey,
                            "chat-retry",
                            bike.id(),
                            12,
                            FinancingType.AGENCY_FINANCING,
                            new BigDecimal("1200000.00"),
                            new BigDecimal("1800000.00"),
                            false,
                            true,
                            "Martín Fernández",
                            "martin@example.com",
                            "s3://motobike-vision/uploads/boleta.pdf",
                            "Cliente aceptó plan 12 cuotas"
                    ));
                };
                futures.add(pool.submit(task));
            }

            ready.await();
            start.countDown();
            for (Future<SalesLead> f : futures) {
                results.add(f.get());
            }
        }

        Set<String> distinctCodes = results.stream().map(SalesLead::code).collect(Collectors.toSet());
        Motorbike reloaded = motorbikeRepository.findById(bike.id()).orElseThrow();

        assertThat(distinctCodes).hasSize(1);
        assertThat(reloaded.stock()).isEqualTo(4);
    }

    @Test
    void humanRejectionReleasesReservedStockAndPreventsSecondReview() {
        Motorbike bike = motorbikeRepository.save(new Motorbike(
                null, "Bajaj", "Rouser NS 200 HITL", 200, 2026, "NAKED",
                new BigDecimal("5850000.00"), 3, true
        ));

        SalesLead lead = createSalesLeadUseCase.execute(new CreateSalesLeadCommand(
                "hitl-key-" + bike.id(),
                "chat-hitl",
                bike.id(),
                18,
                FinancingType.AGENCY_FINANCING,
                new BigDecimal("1500000.00"),
                new BigDecimal("1727750.99"),
                false,
                true,
                "Martín Fernández",
                "+5491155551234",
                "s3://motobike-vision/uploads/2026-12-02/boleta.pdf",
                "Boleta validada con 0.98 de confianza"
        ));

        assertThat(lead.status()).isEqualTo(SalesLeadStatus.PENDING_HUMAN_REVIEW);
        assertThat(lead.stockReserved()).isTrue();
        assertThat(lead.registrationTotalArs()).isEqualByComparingTo("475250.00");
        assertThat(lead.onRoadPriceArs()).isEqualByComparingTo("6325250.00");
        assertThat(lead.totalCashUpfrontArs()).isEqualByComparingTo("1975250.00");
        assertThat(motorbikeRepository.findById(bike.id()).orElseThrow().stock()).isEqualTo(2);

        SalesLead rejected = reviewSalesLeadUseCase.execute(new ReviewSalesLeadCommand(
                lead.code(),
                Decision.REJECT,
                "vendedor.carlos",
                "El recibo no coincide con el DNI al revisar el PDF en S3"
        ));

        assertThat(rejected.status()).isEqualTo(SalesLeadStatus.REJECTED_BY_HUMAN);
        assertThat(rejected.stockReserved()).isFalse();
        assertThat(motorbikeRepository.findById(bike.id()).orElseThrow().stock()).isEqualTo(3);

        // No se puede volver a revisar un anuncio ya cerrado
        assertThatThrownBy(() -> reviewSalesLeadUseCase.execute(new ReviewSalesLeadCommand(
                lead.code(),
                Decision.APPROVE,
                "vendedor.ana",
                "Intento duplicado"
        ))).isInstanceOf(InvalidLeadStateException.class);
    }
}
