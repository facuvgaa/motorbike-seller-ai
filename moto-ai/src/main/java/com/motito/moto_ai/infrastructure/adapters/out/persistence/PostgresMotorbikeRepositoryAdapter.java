package com.motito.moto_ai.infrastructure.adapters.out.persistence;

import java.math.BigDecimal;
import java.util.List;
import java.util.Locale;
import java.util.Optional;

import org.springframework.stereotype.Component;

import com.motito.moto_ai.domain.models.Motorbike;
import com.motito.moto_ai.domain.ports.MotorbikeRepositoryPort;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.entity.MotorbikeEntity;
import com.motito.moto_ai.infrastructure.adapters.out.persistence.repository.SpringDataMotorbikeRepository;

@Component
public class PostgresMotorbikeRepositoryAdapter implements MotorbikeRepositoryPort {

    private final SpringDataMotorbikeRepository repository;

    public PostgresMotorbikeRepositoryAdapter(SpringDataMotorbikeRepository repository) {
        this.repository = repository;
    }

    @Override
    public List<Motorbike> search(
            String brand,
            String model,
            Integer maxDisplacementCc,
            BigDecimal maxPriceArs,
            boolean onlyInStock
    ) {
        String brandFilter = normalize(brand);
        String modelFilter = normalize(model);

        return repository.findByActiveTrue().stream()
                .filter(e -> brandFilter == null || e.getBrand().toLowerCase(Locale.ROOT).contains(brandFilter))
                .filter(e -> modelFilter == null || e.getModel().toLowerCase(Locale.ROOT).contains(modelFilter))
                .filter(e -> maxDisplacementCc == null || e.getDisplacementCc() <= maxDisplacementCc)
                .filter(e -> maxPriceArs == null || e.getPriceArs().compareTo(maxPriceArs) <= 0)
                .filter(e -> !onlyInStock || e.getStock() > 0)
                .map(this::toDomain)
                .toList();
    }

    @Override
    public Optional<Motorbike> findById(Long id) {
        return repository.findById(id).map(this::toDomain);
    }

    @Override
    public Optional<Motorbike> findByIdForUpdate(Long id) {
        return repository.findByIdForUpdate(id).map(this::toDomain);
    }

    @Override
    public Motorbike save(Motorbike motorbike) {
        MotorbikeEntity entity = motorbike.id() != null
                ? repository.findById(motorbike.id()).orElseGet(MotorbikeEntity::new)
                : new MotorbikeEntity();

        entity.setBrand(motorbike.brand());
        entity.setModel(motorbike.model());
        entity.setDisplacementCc(motorbike.displacementCc());
        entity.setYear(motorbike.year());
        entity.setCategory(motorbike.category());
        entity.setPriceArs(motorbike.priceArs());
        entity.setStock(motorbike.stock());
        entity.setActive(motorbike.active());

        return toDomain(repository.saveAndFlush(entity));
    }

    private Motorbike toDomain(MotorbikeEntity e) {
        return new Motorbike(
                e.getId(),
                e.getBrand(),
                e.getModel(),
                e.getDisplacementCc(),
                e.getYear(),
                e.getCategory(),
                e.getPriceArs(),
                e.getStock(),
                e.isActive()
        );
    }

    private String normalize(String value) {
        return (value == null || value.isBlank()) ? null : value.trim().toLowerCase(Locale.ROOT);
    }
}
