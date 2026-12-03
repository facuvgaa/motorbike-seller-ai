package com.motito.moto_ai.infrastructure.adapters.out.persistence.entity;

import java.math.BigDecimal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

@Entity
@Table(name = "motorbikes")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class MotorbikeEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 80)
    private String brand;

    @Column(nullable = false, length = 120)
    private String model;

    @Column(name = "displacement_cc", nullable = false)
    private int displacementCc;

    @Column(name = "model_year", nullable = false)
    private int year;

    @Column(nullable = false, length = 60)
    private String category;

    @Column(name = "price_ars", nullable = false, precision = 14, scale = 2)
    private BigDecimal priceArs;

    @Column(nullable = false)
    private int stock;

    @Column(nullable = false)
    private boolean active;

    @Version
    private Long version;
}
