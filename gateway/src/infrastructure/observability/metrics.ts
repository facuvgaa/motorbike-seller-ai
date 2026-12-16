import {
  Counter,
  Gauge,
  Histogram,
  Registry,
  collectDefaultMetrics,
} from "prom-client";

export interface GatewayMetrics {
  readonly register: Registry;
  readonly httpRequestsTotal: Counter<"method" | "route" | "status_code">;
  readonly httpRequestDurationSeconds: Histogram<"method" | "route" | "status_code">;
  readonly blockedRequestsTotal: Counter<"reason">;
  readonly llmDailyUsage: Gauge;
}

export function createGatewayMetrics(collectDefaults = true): GatewayMetrics {
  const register = new Registry();
  register.setDefaultLabels({ service: "gateway" });

  if (collectDefaults) {
    collectDefaultMetrics({ register, prefix: "motobike_gateway_" });
  }

  const httpRequestsTotal = new Counter({
    name: "motobike_gateway_http_requests_total",
    help: "Total de requests HTTP procesados por el Gateway",
    labelNames: ["method", "route", "status_code"] as const,
    registers: [register],
  });

  const httpRequestDurationSeconds = new Histogram({
    name: "motobike_gateway_http_request_duration_seconds",
    help: "Latencia HTTP del Gateway en segundos",
    labelNames: ["method", "route", "status_code"] as const,
    buckets: [0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 15, 30],
    registers: [register],
  });

  const blockedRequestsTotal = new Counter({
    name: "motobike_gateway_blocked_requests_total",
    help: "Requests bloqueados por seguridad, código de invitación o cuotas anti-abuso",
    labelNames: ["reason"] as const,
    registers: [register],
  });

  const llmDailyUsage = new Gauge({
    name: "motobike_gateway_llm_daily_usage",
    help: "Turnos LLM diarios consumidos globalmente contra el Kill Switch",
    registers: [register],
  });

  return {
    register,
    httpRequestsTotal,
    httpRequestDurationSeconds,
    blockedRequestsTotal,
    llmDailyUsage,
  };
}
