import { Redis } from "ioredis";

import {
  DEFAULT_USAGE_GUARD_CONFIG,
  InMemoryUsageGuardAdapter,
  UsageLimitError,
  secondsUntilNextUtcDay,
  utcDateStamp,
  type ChatQuotaConsumption,
  type UsageGuardConfig,
  type UsageGuardPort,
} from "../../../domain/ports/usageGuardPort.js";

/**
 * Guardián de cuotas y anti-abuso distribuido sobre Redis:
 * - Rate limit por IP (registros/hora y mensajes/minuto)
 * - Cuota diaria por cuenta (mensajes y archivos PDF/imagen)
 * - Kill Switch global diario para proteger el presupuesto de AWS Bedrock
 * - Ownership de chatId por userId (evita acceso cruzado entre cuentas)
 *
 * Si Redis sufre un corte transitorio, cae a un contador local en memoria
 * para no dejar nunca desprotegidos los tokens de Bedrock.
 */
export class RedisUsageGuardAdapter implements UsageGuardPort {
  readonly config: UsageGuardConfig;
  private readonly redis: Redis;
  private readonly fallback: InMemoryUsageGuardAdapter;
  private readonly prefix = "motobike:gateway:guard:";

  constructor(redisUrl: string, config?: Partial<UsageGuardConfig>) {
    this.config = { ...DEFAULT_USAGE_GUARD_CONFIG, ...config };
    this.fallback = new InMemoryUsageGuardAdapter(this.config);
    this.redis = new Redis(redisUrl, {
      maxRetriesPerRequest: 1,
      enableOfflineQueue: false,
      lazyConnect: true,
    });
    this.redis.on("error", () => {
      // Fallback silencioso a memoria local ante cortes transitorios de Redis
    });
  }

  async connect(): Promise<void> {
    try {
      await this.redis.connect();
    } catch {
      // Usará el fallback en memoria hasta que Redis vuelva
    }
  }

  private async incrWithTtl(key: string, ttlSeconds: number): Promise<number> {
    const fullKey = `${this.prefix}${key}`;
    const value = await this.redis.incr(fullKey);
    if (value === 1) {
      await this.redis.expire(fullKey, ttlSeconds);
    }
    return value;
  }

  async checkRegisterLimit(ip: string): Promise<void> {
    try {
      const used = await this.incrWithTtl(`reg:${ip}`, 3600);
      if (used > this.config.registerPerHourPerIp) {
        throw new UsageLimitError(
          429,
          "register_rate_limit",
          "Demasiados intentos de registro desde esta IP. Probá nuevamente en una hora.",
          3600
        );
      }
    } catch (err) {
      if (err instanceof UsageLimitError) throw err;
      await this.fallback.checkRegisterLimit(ip);
    }
  }

  async checkAndConsumeChat(params: {
    ip: string;
    userId: string;
    hasFile: boolean;
  }): Promise<ChatQuotaConsumption> {
    try {
      const ipMinute = await this.incrWithTtl(`ip:chat:${params.ip}`, 60);
      if (ipMinute > this.config.chatPerMinutePerIp) {
        throw new UsageLimitError(
          429,
          "ip_rate_limit",
          "Estás enviando mensajes muy rápido. Esperá unos segundos y volvé a intentar.",
          60
        );
      }

      const day = utcDateStamp();
      const dayTtl = secondsUntilNextUtcDay();

      if (params.hasFile) {
        const userUploads = await this.incrWithTtl(
          `user:uploads:${params.userId}:${day}`,
          dayTtl
        );
        if (userUploads > this.config.dailyUploadsPerUser) {
          throw new UsageLimitError(
            429,
            "user_daily_uploads",
            `Alcanzaste tu límite de ${this.config.dailyUploadsPerUser} archivos por día en la beta.`,
            dayTtl
          );
        }
      }

      const userDailyUsed = await this.incrWithTtl(
        `user:msg:${params.userId}:${day}`,
        dayTtl
      );
      if (userDailyUsed > this.config.dailyMessagesPerUser) {
        throw new UsageLimitError(
          429,
          "user_daily_messages",
          `Alcanzaste tu límite de ${this.config.dailyMessagesPerUser} mensajes por día en la beta.`,
          dayTtl
        );
      }

      const globalUsed = await this.incrWithTtl(`global:llm:${day}`, dayTtl);
      if (globalUsed > this.config.globalDailyLlmCap) {
        throw new UsageLimitError(
          429,
          "global_daily_cap",
          "Se alcanzó el cupo diario global de pruebas beta. Volvé mañana.",
          dayTtl
        );
      }

      return { userDailyUsed, globalDailyUsed: globalUsed };
    } catch (err) {
      if (err instanceof UsageLimitError) throw err;
      return this.fallback.checkAndConsumeChat(params);
    }
  }

  async assertChatOwnership(chatId: string, userId: string): Promise<void> {
    try {
      const key = `${this.prefix}chat_owner:${chatId}`;
      // SET NX EX 86400: reclama el chat atómicamente solo si no tenía dueño
      const claimed = await this.redis.set(key, userId, "EX", 86400, "NX");
      if (claimed === "OK") return;

      const owner = await this.redis.get(key);
      if (owner && owner !== userId) {
        throw new UsageLimitError(
          403,
          "chat_ownership_violation",
          "No tenés permiso para acceder a esta conversación."
        );
      }
    } catch (err) {
      if (err instanceof UsageLimitError) throw err;
      await this.fallback.assertChatOwnership(chatId, userId);
    }
  }

  async close(): Promise<void> {
    await this.redis.quit().catch(() => undefined);
  }
}
