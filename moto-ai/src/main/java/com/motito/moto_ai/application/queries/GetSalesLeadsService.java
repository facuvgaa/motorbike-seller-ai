package com.motito.moto_ai.application.queries;

import java.util.List;

import com.motito.moto_ai.domain.exceptions.SalesLeadNotFoundException;
import com.motito.moto_ai.domain.models.SalesLead;
import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;
import com.motito.moto_ai.domain.ports.SalesLeadRepositoryPort;

public class GetSalesLeadsService implements GetSalesLeadsUseCase {

    private final SalesLeadRepositoryPort salesLeadRepository;

    public GetSalesLeadsService(SalesLeadRepositoryPort salesLeadRepository) {
        this.salesLeadRepository = salesLeadRepository;
    }

    @Override
    public List<SalesLead> list(SalesLeadStatus status) {
        if (status == null) {
            return salesLeadRepository.findAll();
        }
        return salesLeadRepository.findByStatus(status);
    }

    @Override
    public SalesLead getByCode(String code) {
        return salesLeadRepository.findByCode(code)
                .orElseThrow(() -> new SalesLeadNotFoundException(code));
    }
}
