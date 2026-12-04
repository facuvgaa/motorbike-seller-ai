import type { UploadedFile } from "../../../domain/models/chat.js";
import type {
  BitacoraServicePort,
  CatalogServicePort,
  SellReplyResult,
  SellServicePort,
  VisionIngestResult,
  VisionServicePort,
} from "../../../domain/ports/servicesPort.js";

export class DownstreamHttpError extends Error {
  constructor(
    public readonly statusCode: number,
    public readonly body: string
  ) {
    super(`Downstream HTTP ${statusCode}: ${body}`);
  }
}

async function parseJsonOrThrow<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    const text = await resp.text();
    throw new DownstreamHttpError(resp.status, text);
  }
  return (await resp.json()) as T;
}

export class HttpVisionServiceAdapter implements VisionServicePort {
  constructor(private readonly baseUrl: string) {}

  async ingest(
    chatId: string,
    file: UploadedFile,
    userMessage?: string
  ): Promise<VisionIngestResult> {
    const form = new FormData();
    form.append("chat_id", chatId);
    if (userMessage) {
      form.append("user_message", userMessage);
    }
    const blob = new Blob([new Uint8Array(file.buffer)], {
      type: file.mimeType,
    });
    form.append("file", blob, file.filename);

    const resp = await fetch(`${this.baseUrl}/vision/ingest`, {
      method: "POST",
      body: form,
      signal: AbortSignal.timeout(15_000),
    });
    return parseJsonOrThrow<VisionIngestResult>(resp);
  }
}

export class HttpSellServiceAdapter implements SellServicePort {
  constructor(private readonly baseUrl: string) {}

  async chat(chatId: string, userMessage: string): Promise<SellReplyResult> {
    const resp = await fetch(`${this.baseUrl}/sell/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: chatId, user_message: userMessage }),
      signal: AbortSignal.timeout(45_000),
    });
    return parseJsonOrThrow<SellReplyResult>(resp);
  }

  async closeConversation(chatId: string): Promise<unknown> {
    const resp = await fetch(
      `${this.baseUrl}/sell/chat/${encodeURIComponent(chatId)}/close`,
      {
        method: "POST",
        signal: AbortSignal.timeout(10_000),
      }
    );
    return parseJsonOrThrow(resp);
  }

  async listConversations(limit = 50): Promise<unknown> {
    const resp = await fetch(
      `${this.baseUrl}/sell/conversations?limit=${limit}`,
      { signal: AbortSignal.timeout(10_000) }
    );
    return parseJsonOrThrow(resp);
  }
}

export class HttpBitacoraServiceAdapter implements BitacoraServicePort {
  constructor(private readonly baseUrl: string) {}

  async listEntries(statusFilter?: string): Promise<unknown> {
    const qs = statusFilter
      ? `?status_filter=${encodeURIComponent(statusFilter)}`
      : "";
    const resp = await fetch(`${this.baseUrl}/hitl/entries${qs}`, {
      signal: AbortSignal.timeout(15_000),
    });
    return parseJsonOrThrow(resp);
  }

  async getEntryDetail(
    code: string,
    includeAiSummary = true
  ): Promise<unknown> {
    const resp = await fetch(
      `${this.baseUrl}/hitl/entries/${encodeURIComponent(code)}?include_ai_summary=${includeAiSummary}`,
      { signal: AbortSignal.timeout(30_000) }
    );
    return parseJsonOrThrow(resp);
  }

  async reviewEntry(
    code: string,
    payload: {
      decision: "APPROVE" | "REJECT";
      reviewed_by: string;
      human_notes?: string;
    }
  ): Promise<unknown> {
    const resp = await fetch(
      `${this.baseUrl}/hitl/entries/${encodeURIComponent(code)}/review`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(15_000),
      }
    );
    return parseJsonOrThrow(resp);
  }
}

export class HttpCatalogServiceAdapter implements CatalogServicePort {
  constructor(private readonly baseUrl: string) {}

  async searchMotorbikes(params: Record<string, string>): Promise<unknown> {
    const qs = new URLSearchParams(params).toString();
    const url = `${this.baseUrl}/api/motorbikes${qs ? `?${qs}` : ""}`;
    const resp = await fetch(url, { signal: AbortSignal.timeout(10_000) });
    return parseJsonOrThrow(resp);
  }
}
