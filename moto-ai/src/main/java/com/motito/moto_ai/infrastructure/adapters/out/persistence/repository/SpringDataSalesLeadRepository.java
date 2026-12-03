package com.motito.moto_ai.infrastructure.adapters.out.persistence.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.entity.SalesLeadEntity;

import jakarta.persistence.LockModeType;

public interface SpringDataSalesLeadRepository extends JpaRepository<SalesLeadEntity, Long> {

    Optional<SalesLeadEntity> findByIdempotencyKey(String idempotencyKey);

    Optional<SalesLeadEntity> findByCode(String code);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT s FROM SalesLeadEntity s WHERE s.code = :code")
    Optional<SalesLeadEntity> findByCodeForUpdate(@Param("code") String code);

    List<SalesLeadEntity> findByStatusOrderByCreatedAtDesc(SalesLeadStatus status);

    List<SalesLeadEntity> findAllByOrderByCreatedAtDesc();
}
