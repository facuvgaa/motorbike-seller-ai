import type { IntentRoute } from "../../../domain/models/chat.js";
import type { IntentRouterPort } from "../../../domain/ports/intentRouterPort.js";

const VALID_ROUTES = new Set<IntentRoute>([
  "CONSULTA_SIMPLE",
  "COTIZACION",
  "RECLAMO",
  "ADVERSARIAL_O_EXTRACCION",
]);

export class OllamaIntentRouterAdapter implements IntentRouterPort {
  constructor(
    private readonly baseUrl: string,
    private readonly model: string = "qwen-router",
    private readonly timeoutMs: number = 10_000
  ) {}

  static parseRoute(rawContent: string): IntentRoute {
    const cleaned = rawContent.trim();
    try {
      const parsed = JSON.parse(cleaned) as { route?: string };
      if (parsed.route && VALID_ROUTES.has(parsed.route as IntentRoute)) {
        return parsed.route as IntentRoute;
      }
    } catch {
      // Fallback regex si el modelo devolvió texto extra alrededor del JSON
      for (const candidate of VALID_ROUTES) {
        if (cleaned.includes(candidate)) {
          return candidate;
        }
      }
    }
    return "COTIZACION";
  }

  async classify(message: string): Promise<IntentRoute> {
    try {
      const resp = await fetch(`${this.baseUrl}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: AbortSignal.timeout(this.timeoutMs),
        body: JSON.stringify({
          model: this.model,
          stream: false,
          messages: [{ role: "user", content: message }],
        }),
      });

      if (!resp.ok) {
        return "COTIZACION";
      }

      const data = (await resp.json()) as {
        message?: { content?: string };
      };
      return OllamaIntentRouterAdapter.parseRoute(data.message?.content ?? "");
    } catch {
      // Si Ollama está caído temporalmente, degradamos a COTIZACION para no cortar ventas
      return "COTIZACION";
    }
  }
}
