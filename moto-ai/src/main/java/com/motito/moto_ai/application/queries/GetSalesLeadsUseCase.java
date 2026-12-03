package com.motito.moto_ai.application.queries;

import java.util.List;

import com.motito.moto_ai.domain.models.SalesLead;
import com.motito.moto_ai.domain.models.SalesLead.SalesLeadStatus;

public interface GetSalesLeadsUseCase {
    List<SalesLead> list(SalesLeadStatus status);

    SalesLead getByCode(String code);
}
