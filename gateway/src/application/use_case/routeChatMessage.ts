import {
  STATIC_REPLIES,
  type ChatGatewayResponse,
  type IntentRoute,
  type RouteChatCommand,
} from "../../domain/models/chat.js";
import type { IntentRouterPort } from "../../domain/ports/intentRouterPort.js";
import type {
  SellServicePort,
  VisionServicePort,
} from "../../domain/ports/servicesPort.js";

export class RouteChatMessageUseCase {
  constructor(
    private readonly router: IntentRouterPort,
    private readonly vision: VisionServicePort,
    private readonly sell: SellServicePort
  ) {}

  async execute(command: RouteChatCommand): Promise<ChatGatewayResponse> {
    const text = command.userMessage?.trim() ?? "";

    // 1. Si hay texto, SIEMPRE pasa primero por `qwen-router` (filtro de seguridad + intención)
    let route: IntentRoute = "COTIZACION";
    if (text.length > 0) {
      route = await this.router.classify(text);
    }

    // 2. Firewall: bloquea ataques adversariales / extracción antes de tocar MinIO o Bedrock
    if (route === "ADVERSARIAL_O_EXTRACCION") {
      return {
        chatId: command.chatId,
        route,
        reply: STATIC_REPLIES.ADVERSARIAL_O_EXTRACCION,
        asyncPending: false,
        blocked: true,
      };
    }

    // 3. Si adjuntó archivo (boleta PDF / foto de moto / DNI), va al pipeline async de `vision`
    if (command.file) {
      const ingest = await this.vision.ingest(
        command.chatId,
        command.file,
        text || undefined
      );
      return {
        chatId: command.chatId,
        route: "COTIZACION",
        reply:
          "Recibí tu archivo y lo estoy analizando. En unos segundos te respondo acá mismo con la cotización.",
        asyncPending: true,
        blocked: false,
        eventId: ingest.event_id,
        imageId: ingest.image_id,
      };
    }

    // 4. Respuestas rápidas para FAQs y reclamos (sin gastar tokens en Bedrock)
    if (route === "CONSULTA_SIMPLE" || route === "RECLAMO") {
      return {
        chatId: command.chatId,
        route,
        reply: STATIC_REPLIES[route],
        asyncPending: false,
        blocked: false,
      };
    }

    // 5. COTIZACION solo texto -> directo al agente vendedor `sell_ai` (LangGraph + MCP moto-ai)
    const sellReply = await this.sell.chat(command.chatId, text);
    return {
      chatId: command.chatId,
      route: "COTIZACION",
      reply: sellReply.reply,
      asyncPending: false,
      blocked: false,
      salesLeadCode: sellReply.sales_lead_code ?? null,
      conversationCompleted: sellReply.conversation_completed ?? false,
    };
  }
}
