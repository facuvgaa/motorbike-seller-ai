import { RouteChatMessageUseCase } from "./application/use_case/routeChatMessage.js";
import {
  HttpBitacoraServiceAdapter,
  HttpCatalogServiceAdapter,
  HttpSellServiceAdapter,
  HttpVisionServiceAdapter,
} from "./infrastructure/adapters/http/downstreamHttpAdapters.js";
import { OllamaIntentRouterAdapter } from "./infrastructure/adapters/ollama/ollamaIntentRouterAdapter.js";
import { buildGatewayServer } from "./infrastructure/api/server.js";
import { loadConfig } from "./infrastructure/config.js";

async function start(): Promise<void> {
  const config = loadConfig();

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
    sellService: sell,
    bitacoraService: bitacora,
    catalogService: catalog,
    sellAiBaseUrl: config.sellAiBaseUrl,
  });

  await app.listen({ host: "0.0.0.0", port: config.port });
  console.log(`Motobike Gateway (Node/Fastify) escuchando en http://localhost:${config.port}`);
}

start().catch((err) => {
  console.error("Error arrancando gateway:", err);
  process.exit(1);
});
