package com.motito.moto_ai.infrastructure.adapters.in.rest;

import java.time.Instant;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import com.motito.moto_ai.domain.exceptions.FinancingPlanNotFoundException;
import com.motito.moto_ai.domain.exceptions.InsufficientStockException;
import com.motito.moto_ai.domain.exceptions.InvalidLeadStateException;
import com.motito.moto_ai.domain.exceptions.MotorbikeNotFoundException;
import com.motito.moto_ai.domain.exceptions.SalesLeadNotFoundException;

@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler({
            MotorbikeNotFoundException.class,
            FinancingPlanNotFoundException.class,
            SalesLeadNotFoundException.class
    })
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public Map<String, Object> handleNotFound(RuntimeException ex) {
        return error("NOT_FOUND", ex.getMessage());
    }

    @ExceptionHandler({InsufficientStockException.class, InvalidLeadStateException.class})
    @ResponseStatus(HttpStatus.CONFLICT)
    public Map<String, Object> handleConflict(RuntimeException ex) {
        return error("CONFLICT", ex.getMessage());
    }

    @ExceptionHandler(IllegalArgumentException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Map<String, Object> handleBadRequest(IllegalArgumentException ex) {
        return error("BAD_REQUEST", ex.getMessage());
    }

    private Map<String, Object> error(String code, String message) {
        return Map.of(
                "error", code,
                "message", message,
                "timestamp", Instant.now().toString()
        );
    }
}
