import {
  ClientAuthUseCase,
  CloserAuthUseCase,
} from "./application/use_case/authUseCases.js";
import { RouteChatMessageUseCase } from "./application/use_case/routeChatMessage.js";
import { JwtTokenService } from "./infrastructure/adapters/auth/jwtTokenService.js";
import {
  HttpBitacoraServiceAdapter,
  HttpCatalogServiceAdapter,
  HttpSellServiceAdapter,
  HttpVisionServiceAdapter,
} from "./infrastructure/adapters/http/downstreamHttpAdapters.js";
import { OllamaIntentRouterAdapter } from "./infrastructure/adapters/ollama/ollamaIntentRouterAdapter.js";
import { PostgresClientAuthAdapter } from "./infrastructure/adapters/postgres/postgresClientAuthAdapter.js";
import { PostgresCloserAuthAdapter } from "./infrastructure/adapters/postgres/postgresCloserAuthAdapter.js";
import { buildGatewayServer } from "./infrastructure/api/server.js";
import { loadConfig } from "./infrastructure/config.js";

async function start(): Promise<void> {
  const config = loadConfig();

  // 2 Bases de datos Postgres completamente aisladas (puertos 5433 y 5434)
  const clientAuthRepo = new PostgresClientAuthAdapter(config.clientsAuthDbUrl);
  const closerAuthRepo = new PostgresCloserAuthAdapter(config.closersAuthDbUrl);
  await clientAuthRepo.initSchema();
  await closerAuthRepo.initSchemaAndSeed(
    config.defaultCloserEmail,
    config.defaultCloserPassword,
    config.defaultCloserName
  );

  const tokenService = new JwtTokenService(
    config.clientJwtSecret,
    config.closerJwtSecret
  );
  const clientAuthUseCase = new ClientAuthUseCase(clientAuthRepo, tokenService);
  const closerAuthUseCase = new CloserAuthUseCase(closerAuthRepo, tokenService);

  const router = new OllamaIntentRouterAdapter(
    config.ollamaBaseUrl,
    config.ollamaRouterModel
  );
  const vision = new HttpVisionServiceAdapter(config.visionBaseUrl);
  const sell = new HttpSellServiceAdapter(config.sellAiBaseUrl);
  const bitacora = new HttpBitacoraServiceAdapter(config.hitlBaseUrl);
  const catalog = new HttpCatalogServiceAdapter(config.motoAiBaseUrl);
  const routeChatUseCase = new RouteChatMessageUseCase(router, vision, sell);

  const app = await buildGatewayServer({
    routeChatUseCase,
    clientAuthUseCase,
    closerAuthUseCase,
    tokenService,
    sellService: sell,
    bitacoraService: bitacora,
    catalogService: catalog,
    sellAiBaseUrl: config.sellAiBaseUrl,
  });

  await app.listen({ host: "0.0.0.0", port: config.port });
  console.log(
    `Motobike Gateway (Node/Fastify + Dual Auth DBs) escuchando en http://localhost:${config.port}`
  );
}

start().catch((err) => {
  console.error("Error arrancando gateway:", err);
  process.exit(1);
});
