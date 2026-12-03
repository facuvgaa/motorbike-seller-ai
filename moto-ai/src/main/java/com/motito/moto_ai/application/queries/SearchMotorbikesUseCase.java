package com.motito.moto_ai.application.queries;

import java.util.List;

import com.motito.moto_ai.domain.models.Motorbike;

public interface SearchMotorbikesUseCase {
    List<Motorbike> execute(SearchMotorbikesQuery query);
}
