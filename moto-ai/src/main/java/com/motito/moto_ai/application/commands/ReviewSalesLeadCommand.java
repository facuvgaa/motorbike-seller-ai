package com.motito.moto_ai.application.commands;

public record ReviewSalesLeadCommand(
        String code,
        Decision decision,
        String reviewedBy,
        String humanNotes
) {
    public enum Decision {
        APPROVE,
        REJECT
    }

    public ReviewSalesLeadCommand {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code es obligatorio");
        }
        if (decision == null) {
            throw new IllegalArgumentException("decision es obligatorio (APPROVE o REJECT)");
        }
        if (reviewedBy == null || reviewedBy.isBlank()) {
            throw new IllegalArgumentException("reviewedBy es obligatorio");
        }
    }
}
