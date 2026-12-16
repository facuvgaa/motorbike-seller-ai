import { Redis } from "ioredis";

import type { ActiveChatStorePort } from "../../../domain/ports/activeChatStorePort.js";

/**
 * Almacena el estado de chats activos en Redis (con TTL) para que múltiples réplicas
 * de `gateway` detrás de un Load Balancer compartan el sticky routing (100% stateless).
 * Fail-open: si Redis parpadea, no rompe el chat del cliente.
 */
export class RedisActiveChatStoreAdapter implements ActiveChatStorePort {
  private readonly redis: Redis;
  private readonly ttlSeconds: number;
  private readonly prefix = "motobike:gateway:active_chat:";

  constructor(redisUrl: string, ttlSeconds = 3600) {
    this.redis = new Redis(redisUrl, {
      maxRetriesPerRequest: 1,
      enableOfflineQueue: false,
      lazyConnect: true,
    });
    this.redis.on("error", () => {
      // Fail-open silencioso para no tumbar el proceso ante cortes transitorios de Redis
    });
    this.ttlSeconds = ttlSeconds;
  }

  async connect(): Promise<void> {
    try {
      await this.redis.connect();
    } catch {
      // Seguimos fail-open
    }
  }

  async isActive(chatId: string): Promise<boolean> {
    try {
      const exists = await this.redis.exists(`${this.prefix}${chatId}`);
      return exists === 1;
    } catch {
      return false;
    }
  }

  async markActive(chatId: string): Promise<void> {
    try {
      await this.redis.set(`${this.prefix}${chatId}`, "1", "EX", this.ttlSeconds);
    } catch {
      // Fail-open
    }
  }

  async markClosed(chatId: string): Promise<void> {
    try {
      await this.redis.del(`${this.prefix}${chatId}`);
    } catch {
      // Fail-open
    }
  }

  async close(): Promise<void> {
    await this.redis.quit().catch(() => undefined);
  }
}
