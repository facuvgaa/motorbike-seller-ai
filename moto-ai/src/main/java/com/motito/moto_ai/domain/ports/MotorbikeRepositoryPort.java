package com.motito.moto_ai.domain.ports;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import com.motito.moto_ai.domain.models.Motorbike;

public interface MotorbikeRepositoryPort {
    List<Motorbike> search(String brand, String model, Integer maxDisplacementCc, BigDecimal maxPriceArs, boolean onlyInStock);

    Optional<Motorbike> findById(Long id);

    /**
     * Obtiene la moto con bloqueo pesimista (SELECT ... FOR UPDATE)
     * para evitar condiciones de carrera al reservar o liberar stock.
     */
    Optional<Motorbike> findByIdForUpdate(Long id);

    Motorbike save(Motorbike motorbike);
}
