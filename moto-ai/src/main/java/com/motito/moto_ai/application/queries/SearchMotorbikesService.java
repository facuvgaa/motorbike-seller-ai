package com.motito.moto_ai.application.queries;

import java.util.List;

import com.motito.moto_ai.domain.models.Motorbike;
import com.motito.moto_ai.domain.ports.MotorbikeRepositoryPort;

public class SearchMotorbikesService implements SearchMotorbikesUseCase {

    private final MotorbikeRepositoryPort motorbikeRepository;

    public SearchMotorbikesService(MotorbikeRepositoryPort motorbikeRepository) {
        this.motorbikeRepository = motorbikeRepository;
    }

    @Override
    public List<Motorbike> execute(SearchMotorbikesQuery query) {
        return motorbikeRepository.search(
                query.brand(),
                query.model(),
                query.maxDisplacementCc(),
                query.maxPriceArs(),
                query.onlyInStock()
        );
    }
}
