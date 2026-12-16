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
  redisUrl?: string;
  clientsAuthDbUrl: string;
  closersAuthDbUrl: string;
  clientJwtSecret: string;
  closerJwtSecret: string;
  defaultCloserEmail: string;
  defaultCloserPassword: string;
  defaultCloserName: string;
  betaInviteCode?: string;
  registerPerHourPerIp: number;
  chatPerMinutePerIp: number;
  dailyMessagesPerUser: number;
  dailyUploadsPerUser: number;
  globalDailyLlmCap: number;
  maxMessageChars: number;
  maxFileSizeBytes: number;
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
    redisUrl: process.env.REDIS_URL?.trim() || undefined,
    clientsAuthDbUrl:
      process.env.CLIENTS_AUTH_DB_URL ??
      "postgresql://clients_auth_admin:clients_secret_123@localhost:5433/clients_auth_db",
    closersAuthDbUrl:
      process.env.CLOSERS_AUTH_DB_URL ??
      "postgresql://closers_auth_admin:closers_secret_123@localhost:5434/closers_auth_db",
    clientJwtSecret:
      process.env.CLIENT_JWT_SECRET ?? "dev-client-jwt-secret-super-seguro-2026",
    closerJwtSecret:
      process.env.CLOSER_JWT_SECRET ?? "dev-closer-jwt-secret-diferente-2026",
    defaultCloserEmail: process.env.DEFAULT_CLOSER_EMAIL ?? "closer@motobike.com",
    defaultCloserPassword: process.env.DEFAULT_CLOSER_PASSWORD ?? "Closer123!",
    defaultCloserName: process.env.DEFAULT_CLOSER_NAME ?? "Facu Closer",
    betaInviteCode: process.env.BETA_INVITE_CODE?.trim() || undefined,
    registerPerHourPerIp: Number(process.env.RATE_LIMIT_REGISTER_PER_HOUR ?? "5"),
    chatPerMinutePerIp: Number(process.env.RATE_LIMIT_CHAT_PER_MIN ?? "12"),
    dailyMessagesPerUser: Number(process.env.QUOTA_DAILY_MESSAGES_PER_USER ?? "25"),
    dailyUploadsPerUser: Number(process.env.QUOTA_DAILY_UPLOADS_PER_USER ?? "3"),
    globalDailyLlmCap: Number(process.env.QUOTA_GLOBAL_DAILY_LLM_CAP ?? "300"),
    maxMessageChars: Number(process.env.MAX_MESSAGE_CHARS ?? "600"),
    maxFileSizeBytes:
      Number(process.env.MAX_FILE_SIZE_MB ?? "5") * 1024 * 1024,
  };
}
