package com.motito.moto_ai.domain.ports;

import java.util.List;
import java.util.Optional;

import com.motito.moto_ai.domain.models.SalesLead;
import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;

public interface SalesLeadRepositoryPort {
    Optional<SalesLead> findByIdempotencyKey(String idempotencyKey);

    Optional<SalesLead> findByCode(String code);

    /**
     * Obtiene el anuncio de venta con bloqueo pesimista para evitar
     * doble aprobación/rechazo concurrente por humanos.
     */
    Optional<SalesLead> findByCodeForUpdate(String code);

    List<SalesLead> findByStatus(SalesLeadStatus status);

    List<SalesLead> findAll();

    SalesLead save(SalesLead salesLead);
}
