import cors from "@fastify/cors";
import multipart from "@fastify/multipart";
import Fastify, { type FastifyInstance, type FastifyRequest } from "fastify";

import {
  AuthError,
  type ClientAuthUseCase,
  type CloserAuthUseCase,
} from "../../application/use_case/authUseCases.js";
import type { RouteChatMessageUseCase } from "../../application/use_case/routeChatMessage.js";
import type {
  ClientTokenClaims,
  CloserRole,
  CloserTokenClaims,
} from "../../domain/models/auth.js";
import {
  STATIC_REPLIES,
  type UploadedFile,
} from "../../domain/models/chat.js";
import type { TokenServicePort } from "../../domain/ports/authPorts.js";
import type {
  BitacoraServicePort,
  CatalogServicePort,
  SellServicePort,
} from "../../domain/ports/servicesPort.js";
import { DownstreamHttpError } from "../adapters/http/downstreamHttpAdapters.js";

export interface ServerDeps {
  routeChatUseCase: RouteChatMessageUseCase;
  clientAuthUseCase: ClientAuthUseCase;
  closerAuthUseCase: CloserAuthUseCase;
  tokenService: TokenServicePort;
  sellService: SellServicePort;
  bitacoraService: BitacoraServicePort;
  catalogService: CatalogServicePort;
  sellAiBaseUrl: string;
}

function extractBearerToken(
  request: FastifyRequest,
  allowQueryToken = false
): string | null {
  const auth = request.headers.authorization;
  if (auth && auth.startsWith("Bearer ")) {
    return auth.slice("Bearer ".length).trim();
  }
  if (allowQueryToken) {
    const q = request.query as Record<string, unknown> | undefined;
    if (q && typeof q.token === "string" && q.token.trim()) {
      return q.token.trim();
    }
  }
  return null;
}

export async function buildGatewayServer(
  deps: ServerDeps
): Promise<FastifyInstance> {
  const app = Fastify({ logger: false });

  await app.register(cors, { origin: true });
  await app.register(multipart, {
    limits: { fileSize: 15 * 1024 * 1024 },
  });

  const requireClient = (
    request: FastifyRequest,
    allowQueryToken = false
  ): ClientTokenClaims => {
    const token = extractBearerToken(request, allowQueryToken);
    if (!token) {
      throw new AuthError(401, "Token de cliente requerido");
    }
    try {
      return deps.tokenService.verifyClient(token);
    } catch {
      throw new AuthError(401, "Token de cliente inválido o expirado");
    }
  };

  const requireCloser = (request: FastifyRequest): CloserTokenClaims => {
    const token = extractBearerToken(request, false);
    if (!token) {
      throw new AuthError(401, "Token de closer requerido");
    }
    try {
      return deps.tokenService.verifyCloser(token);
    } catch {
      throw new AuthError(401, "Acceso denegado: se requiere sesión de closer");
    }
  };

  app.setErrorHandler((err, _req, reply) => {
    if (err instanceof AuthError) {
      reply.code(err.statusCode).send({ error: err.message });
      return;
    }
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
    auth: {
      clientDb: "clients_auth_db (isolated)",
      closerDb: "closers_auth_db (isolated)",
    },
    endpoints: [
      "GET /api/health",
      "POST /api/auth/client/register",
      "POST /api/auth/client/login",
      "POST /api/auth/closer/login",
      "POST /api/chat (Client JWT)",
      "GET /api/chat/:chatId/stream (Client JWT)",
      "GET /api/motorbikes (Client JWT)",
      "GET /api/bitacora (Closer JWT)",
      "GET /api/bitacora/:code (Closer JWT)",
      "PATCH /api/bitacora/:code/review (Closer JWT)",
    ],
  }));

  app.get("/api/health", async () => ({
    status: "ok",
    service: "motobike-gateway-node",
  }));

  // --- AUTH CLIENTES (DB #1: clients_auth_db) ---
  app.post<{
    Body: {
      email: string;
      password: string;
      fullName: string;
      dni?: string;
      phone?: string;
    };
  }>("/api/auth/client/register", async (request, reply) => {
    const session = await deps.clientAuthUseCase.register(request.body);
    return reply.code(201).send(session);
  });

  app.post<{ Body: { email: string; password: string } }>(
    "/api/auth/client/login",
    async (request) =>
      deps.clientAuthUseCase.login(request.body.email, request.body.password)
  );

  app.get("/api/auth/client/me", async (request) => requireClient(request));

  // --- AUTH CLOSERS / VENDEDORES (DB #2: closers_auth_db) ---
  app.post<{ Body: { email: string; password: string } }>(
    "/api/auth/closer/login",
    async (request) =>
      deps.closerAuthUseCase.login(request.body.email, request.body.password)
  );

  app.post<{
    Body: { email: string; password: string; fullName: string; role?: CloserRole };
  }>("/api/auth/closer/register", async (request, reply) => {
    const claims = requireCloser(request);
    if (claims.role !== "SUPERVISOR") {
      throw new AuthError(403, "Solo un SUPERVISOR puede dar de alta closers");
    }
    const created = await deps.closerAuthUseCase.registerCloser(request.body);
    return reply.code(201).send(created);
  });

  app.get("/api/auth/closer/me", async (request) => requireCloser(request));

  // --- RUTAS EXCLUSIVAS DE CLIENTE (requieren Client JWT) ---
  app.post("/api/chat", async (request, reply) => {
    requireClient(request);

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

  app.post<{ Body: { chat_id?: string; chatId?: string; user_message?: string; userMessage?: string } }>(
    "/api/chat/stream",
    async (request, reply) => {
      requireClient(request);

      const body = (request.body ?? {}) as Record<string, unknown>;
      const chatId = String(body.chat_id ?? body.chatId ?? "").trim();
      const userMessage = String(body.user_message ?? body.userMessage ?? "").trim();

      if (!chatId || !userMessage) {
        return reply
          .code(400)
          .send({ error: "chat_id y user_message son obligatorios" });
      }

      const route = await deps.routeChatUseCase.resolveRoute(chatId, userMessage);

      reply.raw.writeHead(200, {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        Connection: "keep-alive",
        "X-Accel-Buffering": "no",
        "Access-Control-Allow-Origin": "*",
      });

      const writeSse = (event: string, data: unknown) => {
        reply.raw.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`);
      };

      if (
        route === "ADVERSARIAL_O_EXTRACCION" ||
        route === "CONSULTA_SIMPLE" ||
        route === "RECLAMO"
      ) {
        writeSse("done", {
          chat_id: chatId,
          route,
          reply: STATIC_REPLIES[route],
          blocked: route === "ADVERSARIAL_O_EXTRACCION",
          sales_lead_code: null,
          conversation_completed: false,
        });
        reply.raw.end();
        return reply;
      }

      deps.routeChatUseCase.markActiveSalesChat(chatId);
      const controller = new AbortController();
      request.raw.on("close", () => controller.abort());

      try {
        const upstream = await fetch(`${deps.sellAiBaseUrl}/sell/chat/stream`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "text/event-stream",
          },
          body: JSON.stringify({ chat_id: chatId, user_message: userMessage }),
          signal: controller.signal,
        });

        if (!upstream.ok || !upstream.body) {
          writeSse("error", {
            error: `Error conectando con sell_ai (${upstream.status})`,
          });
          reply.raw.end();
          return reply;
        }

        const reader = upstream.body.getReader();
        const decoder = new TextDecoder();
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          const chunkBuf = Buffer.from(value);
          reply.raw.write(chunkBuf);
          const textChunk = decoder.decode(value, { stream: true });
          if (textChunk.includes('"conversation_completed": true') || textChunk.includes('"conversation_completed":true')) {
            deps.routeChatUseCase.markClosed(chatId);
          }
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          writeSse("error", {
            error: err instanceof Error ? err.message : "Error en streaming",
          });
        }
      } finally {
        reply.raw.end();
      }
      return reply;
    }
  );

  app.get<{ Params: { chatId: string } }>(
    "/api/chat/:chatId/stream",
    async (request, reply) => {
      requireClient(request, true);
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
    async (request) => {
      requireClient(request);
      return deps.sellService.closeConversation(request.params.chatId);
    }
  );

  app.get<{ Querystring: Record<string, string> }>(
    "/api/motorbikes",
    async (request) => {
      requireClient(request);
      return deps.catalogService.searchMotorbikes(request.query);
    }
  );

  // --- RUTAS EXCLUSIVAS DE CLOSER / HITL (requieren Closer JWT) ---
  app.get<{ Querystring: { limit?: string } }>(
    "/api/conversations",
    async (request) => {
      requireCloser(request);
      return deps.sellService.listConversations(
        request.query.limit ? Number(request.query.limit) : 50
      );
    }
  );

  app.get<{ Querystring: { status?: string } }>(
    "/api/bitacora",
    async (request) => {
      requireCloser(request);
      return deps.bitacoraService.listEntries(request.query.status);
    }
  );

  app.get<{
    Params: { code: string };
    Querystring: { include_ai_summary?: string };
  }>("/api/bitacora/:code", async (request) => {
    requireCloser(request);
    const includeAi = request.query.include_ai_summary !== "false";
    return deps.bitacoraService.getEntryDetail(request.params.code, includeAi);
  });

  app.patch<{
    Params: { code: string };
    Body: {
      decision: "APPROVE" | "REJECT";
      human_notes?: string;
    };
  }>("/api/bitacora/:code/review", async (request) => {
    const closer = requireCloser(request);
    // La identidad del revisor viene del JWT verificado, nunca falsificable por el cliente
    return deps.bitacoraService.reviewEntry(request.params.code, {
      decision: request.body.decision,
      reviewed_by: `${closer.fullName} (${closer.email})`,
      human_notes: request.body.human_notes,
    });
  });

  return app;
}
