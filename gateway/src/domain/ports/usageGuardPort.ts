export type UsageBlockReason =
  | "register_rate_limit"
  | "ip_rate_limit"
  | "user_daily_messages"
  | "user_daily_uploads"
  | "global_daily_cap"
  | "chat_ownership_violation";

export class UsageLimitError extends Error {
  constructor(
    public readonly statusCode: 403 | 429,
    public readonly reason: UsageBlockReason,
    message: string,
    public readonly retryAfterSeconds?: number
  ) {
    super(message);
  }
}

export interface UsageGuardConfig {
  registerPerHourPerIp: number;
  chatPerMinutePerIp: number;
  dailyMessagesPerUser: number;
  dailyUploadsPerUser: number;
  globalDailyLlmCap: number;
  maxMessageChars: number;
  maxFileSizeBytes: number;
}

export const DEFAULT_USAGE_GUARD_CONFIG: UsageGuardConfig = {
  registerPerHourPerIp: 5,
  chatPerMinutePerIp: 12,
  dailyMessagesPerUser: 25,
  dailyUploadsPerUser: 3,
  globalDailyLlmCap: 300,
  maxMessageChars: 600,
  maxFileSizeBytes: 5 * 1024 * 1024,
};

export interface ChatQuotaConsumption {
  userDailyUsed: number;
  globalDailyUsed: number;
}

export interface UsageGuardPort {
  readonly config: UsageGuardConfig;
  checkRegisterLimit(ip: string): Promise<void>;
  checkAndConsumeChat(params: {
    ip: string;
    userId: string;
    hasFile: boolean;
  }): Promise<ChatQuotaConsumption>;
  assertChatOwnership(chatId: string, userId: string): Promise<void>;
}

interface CounterEntry {
  count: number;
  expiresAt: number;
}

export function utcDateStamp(now = new Date()): string {
  return now.toISOString().slice(0, 10);
}

export function secondsUntilNextUtcDay(now = new Date()): number {
  const next = new Date(
    Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1)
  );
  return Math.max(60, Math.ceil((next.getTime() - now.getTime()) / 1000));
}

/**
 * Implementación en memoria (tests unitarios y fallback si Redis no está disponible).
 */
export class InMemoryUsageGuardAdapter implements UsageGuardPort {
  readonly config: UsageGuardConfig;
  private readonly counters = new Map<string, CounterEntry>();
  private readonly chatOwners = new Map<string, { userId: string; expiresAt: number }>();

  constructor(config?: Partial<UsageGuardConfig>) {
    this.config = { ...DEFAULT_USAGE_GUARD_CONFIG, ...config };
  }

  private increment(key: string, ttlSeconds: number): number {
    const now = Date.now();
    const existing = this.counters.get(key);
    if (!existing || existing.expiresAt <= now) {
      const next = { count: 1, expiresAt: now + ttlSeconds * 1000 };
      this.counters.set(key, next);
      return 1;
    }
    existing.count += 1;
    return existing.count;
  }

  async checkRegisterLimit(ip: string): Promise<void> {
    const used = this.increment(`reg:${ip}`, 3600);
    if (used > this.config.registerPerHourPerIp) {
      throw new UsageLimitError(
        429,
        "register_rate_limit",
        "Demasiados intentos de registro desde esta IP. Probá nuevamente en una hora.",
        3600
      );
    }
  }

  async checkAndConsumeChat(params: {
    ip: string;
    userId: string;
    hasFile: boolean;
  }): Promise<ChatQuotaConsumption> {
    const ipMinute = this.increment(`ip:chat:${params.ip}`, 60);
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
      const userUploads = this.increment(`user:uploads:${params.userId}:${day}`, dayTtl);
      if (userUploads > this.config.dailyUploadsPerUser) {
        throw new UsageLimitError(
          429,
          "user_daily_uploads",
          `Alcanzaste tu límite de ${this.config.dailyUploadsPerUser} archivos por día en la beta.`,
          dayTtl
        );
      }
    }

    const userDailyUsed = this.increment(`user:msg:${params.userId}:${day}`, dayTtl);
    if (userDailyUsed > this.config.dailyMessagesPerUser) {
      throw new UsageLimitError(
        429,
        "user_daily_messages",
        `Alcanzaste tu límite de ${this.config.dailyMessagesPerUser} mensajes por día en la beta.`,
        dayTtl
      );
    }

    const globalUsed = this.increment(`global:llm:${day}`, dayTtl);
    if (globalUsed > this.config.globalDailyLlmCap) {
      throw new UsageLimitError(
        429,
        "global_daily_cap",
        "Se alcanzó el cupo diario global de pruebas beta. Volvé mañana.",
        dayTtl
      );
    }

    return { userDailyUsed, globalDailyUsed: globalUsed };
  }

  async assertChatOwnership(chatId: string, userId: string): Promise<void> {
    const now = Date.now();
    const existing = this.chatOwners.get(chatId);
    if (existing && existing.expiresAt > now) {
      if (existing.userId !== userId) {
        throw new UsageLimitError(
          403,
          "chat_ownership_violation",
          "No tenés permiso para acceder a esta conversación."
        );
      }
      return;
    }
    this.chatOwners.set(chatId, { userId, expiresAt: now + 86400 * 1000 });
  }
}
