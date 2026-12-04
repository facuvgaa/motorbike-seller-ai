import path from "node:path";
import { fileURLToPath } from "node:url";
import dotenv from "dotenv";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootEnvPath = path.resolve(__dirname, "../../../.env");
dotenv.config({ path: rootEnvPath });

export interface GatewayConfig {
  port: number;
  ollamaBaseUrl: string;
  ollamaRouterModel: string;
  visionBaseUrl: string;
  sellAiBaseUrl: string;
  hitlBaseUrl: string;
  motoAiBaseUrl: string;
}

export function loadConfig(): GatewayConfig {
  return {
    port: Number(process.env.GATEWAY_PORT ?? "8000"),
    ollamaBaseUrl: (process.env.OLLAMA_BASE_URL ?? "http://localhost:11434").replace(/\/$/, ""),
    ollamaRouterModel: process.env.OLLAMA_ROUTER_MODEL ?? "qwen-router",
    visionBaseUrl: (process.env.VISION_BASE_URL ?? "http://localhost:8002").replace(/\/$/, ""),
    sellAiBaseUrl: (process.env.SELL_AI_BASE_URL ?? "http://localhost:8003").replace(/\/$/, ""),
    hitlBaseUrl: (process.env.HITL_BASE_URL ?? "http://localhost:8004").replace(/\/$/, ""),
    motoAiBaseUrl: (process.env.MOTO_AI_BASE_URL ?? "http://localhost:8080").replace(/\/$/, ""),
  };
}
