package com.motito.moto_ai.domain.exceptions;

public class MotorbikeNotFoundException extends RuntimeException {
    public MotorbikeNotFoundException(Long id) {
        super("No se encontró la moto con id=" + id);
    }
}
