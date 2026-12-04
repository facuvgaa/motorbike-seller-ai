import cors from "@fastify/cors";
import multipart from "@fastify/multipart";
import Fastify, { type FastifyInstance } from "fastify";

import type { RouteChatMessageUseCase } from "../../application/use_case/routeChatMessage.js";
import type { UploadedFile } from "../../domain/models/chat.js";
import type {
  BitacoraServicePort,
  CatalogServicePort,
  SellServicePort,
} from "../../domain/ports/servicesPort.js";
import { DownstreamHttpError } from "../adapters/http/downstreamHttpAdapters.js";

export interface ServerDeps {
  routeChatUseCase: RouteChatMessageUseCase;
  sellService: SellServicePort;
  bitacoraService: BitacoraServicePort;
  catalogService: CatalogServicePort;
  sellAiBaseUrl: string;
}

export async function buildGatewayServer(
  deps: ServerDeps
): Promise<FastifyInstance> {
  const app = Fastify({ logger: false });

  await app.register(cors, { origin: true });
  await app.register(multipart, {
    limits: { fileSize: 15 * 1024 * 1024 },
  });

  app.setErrorHandler((err, _req, reply) => {
    if (err instanceof DownstreamHttpError) {
      reply.code(err.statusCode).send({ error: err.body });
      return;
    }
    const statusCode =
      typeof (err as { statusCode?: number }).statusCode === "number"
        ? (err as { statusCode: number }).statusCode
        : 500;
    const message = err instanceof Error ? err.message : "Internal server error";
    reply.code(statusCode).send({ error: message });
  });

  app.get("/", async () => ({
    service: "motobike-gateway-node",
    status: "ok",
    endpoints: [
      "GET /api/health",
      "POST /api/chat",
      "GET /api/chat/:chatId/stream",
      "POST /api/chat/:chatId/close",
      "GET /api/conversations",
      "GET /api/bitacora",
      "GET /api/bitacora/:code",
      "PATCH /api/bitacora/:code/review",
      "GET /api/motorbikes",
    ],
  }));

  app.get("/api/health", async () => ({
    status: "ok",
    service: "motobike-gateway-node",
  }));

  // Soporta tanto JSON (solo texto) como multipart/form-data (texto + boleta PDF / foto)
  app.post("/api/chat", async (request, reply) => {
    let chatId = "";
    let userMessage: string | undefined;
    let file: UploadedFile | undefined;

    if (request.isMultipart()) {
      for await (const part of request.parts()) {
        if (part.type === "file") {
          const buffer = await part.toBuffer();
          if (buffer.length > 0) {
            file = {
              buffer,
              filename: part.filename || "upload.bin",
              mimeType: part.mimetype || "application/octet-stream",
            };
          }
        } else {
          const val = String(part.value ?? "");
          if (part.fieldname === "chat_id" || part.fieldname === "chatId") {
            chatId = val;
          } else if (
            part.fieldname === "user_message" ||
            part.fieldname === "userMessage"
          ) {
            userMessage = val;
          }
        }
      }
    } else {
      const body = (request.body ?? {}) as Record<string, unknown>;
      chatId = String(body.chat_id ?? body.chatId ?? "");
      const rawMsg = body.user_message ?? body.userMessage;
      userMessage = rawMsg != null ? String(rawMsg) : undefined;
    }

    if (!chatId.trim()) {
      return reply.code(400).send({ error: "chat_id es obligatorio" });
    }
    if (!file && (!userMessage || !userMessage.trim())) {
      return reply
        .code(400)
        .send({ error: "Debe enviarse user_message o un archivo adjunto" });
    }

    const result = await deps.routeChatUseCase.execute({
      chatId: chatId.trim(),
      userMessage,
      file,
    });
    return reply.code(result.asyncPending ? 202 : 200).send(result);
  });

  // Proxy SSE nativo hacia sell_ai para respuestas asíncronas de Kafka (vision.results -> sell_ai)
  app.get<{ Params: { chatId: string } }>(
    "/api/chat/:chatId/stream",
    async (request, reply) => {
      const { chatId } = request.params;
      const controller = new AbortController();
      request.raw.on("close", () => controller.abort());

      const upstream = await fetch(
        `${deps.sellAiBaseUrl}/sell/chat/${encodeURIComponent(chatId)}/stream`,
        {
          headers: { Accept: "text/event-stream" },
          signal: controller.signal,
        }
      );

      if (!upstream.ok || !upstream.body) {
        return reply
          .code(upstream.status || 502)
          .send({ error: "No se pudo conectar al stream SSE de sell_ai" });
      }

      reply.raw.writeHead(200, {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        Connection: "keep-alive",
        "Access-Control-Allow-Origin": "*",
      });

      const reader = upstream.body.getReader();
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          reply.raw.write(Buffer.from(value));
        }
      } catch {
        // Cliente desconectado
      } finally {
        reply.raw.end();
      }
      return reply;
    }
  );

  app.post<{ Params: { chatId: string } }>(
    "/api/chat/:chatId/close",
    async (request) => deps.sellService.closeConversation(request.params.chatId)
  );

  app.get<{ Querystring: { limit?: string } }>(
    "/api/conversations",
    async (request) =>
      deps.sellService.listConversations(
        request.query.limit ? Number(request.query.limit) : 50
      )
  );

  // Proxy hacia Bitácora HITL (`hitl`)
  app.get<{ Querystring: { status?: string } }>(
    "/api/bitacora",
    async (request) => deps.bitacoraService.listEntries(request.query.status)
  );

  app.get<{
    Params: { code: string };
    Querystring: { include_ai_summary?: string };
  }>("/api/bitacora/:code", async (request) => {
    const includeAi = request.query.include_ai_summary !== "false";
    return deps.bitacoraService.getEntryDetail(request.params.code, includeAi);
  });

  app.patch<{
    Params: { code: string };
    Body: {
      decision: "APPROVE" | "REJECT";
      reviewed_by: string;
      human_notes?: string;
    };
  }>("/api/bitacora/:code/review", async (request) =>
    deps.bitacoraService.reviewEntry(request.params.code, request.body)
  );

  // Proxy catálogo en vivo (`moto-ai`)
  app.get<{ Querystring: Record<string, string> }>(
    "/api/motorbikes",
    async (request) => deps.catalogService.searchMotorbikes(request.query)
  );

  return app;
}
