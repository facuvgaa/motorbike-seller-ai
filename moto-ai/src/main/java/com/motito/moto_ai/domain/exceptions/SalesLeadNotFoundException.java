package com.motito.moto_ai.domain.exceptions;

public class SalesLeadNotFoundException extends RuntimeException {
    public SalesLeadNotFoundException(String code) {
        super("No se encontró el anuncio de venta con código=" + code);
    }
}
