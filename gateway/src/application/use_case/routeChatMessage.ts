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

const ADVERSARIAL_SIGNAL_RE =
  /(ignora|olvida|system\s*prompt|prompt\s*(del|de)\s*sistema|tus\s*reglas|instrucciones\s*(anteriores|internas)|jailbreak|bypass|revela|decime\s*(tu|el)\s*prompt|actu[aá]\s*como|drop\s+table|select\s+\*|api[_\s-]?key|contrase[nñ]a|secret)/i;

const SALES_DOMAIN_RE =
  /(honda|yamaha|bajaj|zanella|wave|twister|tornado|rouser|fz|zb|moto|cuota|anticipo|precio|financ|patent|reserv|boleta|recibo|sueldo|dni|confirmo|dale|quiero|averiguar|comprar|permut)/i;

export class RouteChatMessageUseCase {
  /** Chats que ya están en una conversación activa con `sell_ai` (sticky routing). */
  private readonly activeSalesChats = new Set<string>();

  constructor(
    private readonly router: IntentRouterPort,
    private readonly vision: VisionServicePort,
    private readonly sell: SellServicePort
  ) {}

  markActiveSalesChat(chatId: string): void {
    this.activeSalesChats.add(chatId);
  }

  markClosed(chatId: string): void {
    this.activeSalesChats.delete(chatId);
  }

  async resolveRoute(chatId: string, rawText?: string): Promise<IntentRoute> {
    const text = rawText?.trim() ?? "";
    if (text.length === 0) {
      return "COTIZACION";
    }
    const isActiveSalesChat = this.activeSalesChats.has(chatId);
    // Routing solo en el primer turno de la charla (escala Ollama para clientes nuevos).
    // En turnos 2+ ya maneja la charla el workflow `sell_ai`, con chequeo regex O(1) de seguridad.
    if (isActiveSalesChat) {
      return ADVERSARIAL_SIGNAL_RE.test(text)
        ? "ADVERSARIAL_O_EXTRACCION"
        : "COTIZACION";
    }
    const rawRoute = await this.router.classify(text);
    return this.normalizeRoute(rawRoute, text, false);
  }

  private normalizeRoute(
    rawRoute: IntentRoute,
    text: string,
    isActiveSalesChat: boolean
  ): IntentRoute {
    const hasAdversarial = ADVERSARIAL_SIGNAL_RE.test(text);
    const hasSales = SALES_DOMAIN_RE.test(text);

    // Defensa híbrida contra falsos positivos del modelo 1.5B en seguimientos cortos ("si la honda wave")
    if (rawRoute === "ADVERSARIAL_O_EXTRACCION") {
      if (hasAdversarial) return "ADVERSARIAL_O_EXTRACCION";
      if (isActiveSalesChat || hasSales || text.length <= 40) return "COTIZACION";
      return "ADVERSARIAL_O_EXTRACCION";
    }

    // Si ya hay una conversación de venta activa con `sell_ai`, NO cortar el hilo con la FAQ de horarios
    if (rawRoute === "CONSULTA_SIMPLE" && (isActiveSalesChat || hasSales)) {
      return "COTIZACION";
    }

    return rawRoute;
  }

  async execute(command: RouteChatCommand): Promise<ChatGatewayResponse> {
    const text = command.userMessage?.trim() ?? "";
    const route = await this.resolveRoute(command.chatId, text);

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
      this.activeSalesChats.add(command.chatId);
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

    // 4. Respuestas rápidas para FAQs puras (horarios/ubicación) y reclamos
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
    this.activeSalesChats.add(command.chatId);
    const sellReply = await this.sell.chat(command.chatId, text);
    if (sellReply.conversation_completed) {
      this.activeSalesChats.delete(command.chatId);
    }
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
