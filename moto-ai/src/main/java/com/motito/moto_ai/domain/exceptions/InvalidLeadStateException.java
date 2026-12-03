package com.motito.moto_ai.domain.exceptions;

public class InvalidLeadStateException extends RuntimeException {
    public InvalidLeadStateException(String message) {
        super(message);
    }
}
