package com.motito.moto_ai.infrastructure.adapters.out.persistence.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.motito.moto_ai.infrastructure.adapters.out.persistence.entity.MotorbikeEntity;

import jakarta.persistence.LockModeType;

public interface SpringDataMotorbikeRepository extends JpaRepository<MotorbikeEntity, Long> {

    List<MotorbikeEntity> findByActiveTrue();

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT m FROM MotorbikeEntity m WHERE m.id = :id")
    Optional<MotorbikeEntity> findByIdForUpdate(@Param("id") Long id);
}
