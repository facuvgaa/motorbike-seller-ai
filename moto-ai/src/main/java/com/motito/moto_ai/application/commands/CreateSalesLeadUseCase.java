package com.motito.moto_ai.application.commands;

import com.motito.moto_ai.domain.models.SalesLead;

public interface CreateSalesLeadUseCase {
    SalesLead execute(CreateSalesLeadCommand command);
}
