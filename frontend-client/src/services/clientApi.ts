import type {
  ChatGatewayResponse,
  ClientSession,
  Motorbike,
} from "../types/client";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
const STORAGE_KEY = "motobike_client_session";

export function loadStoredSession(): ClientSession | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as ClientSession) : null;
  } catch {
    return null;
  }
}

export function saveStoredSession(session: ClientSession | null): void {
  if (session) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  } else {
    localStorage.removeItem(STORAGE_KEY);
  }
}

async function parseJson<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let msg = `HTTP ${resp.status}`;
    try {
      const data = (await resp.json()) as { error?: string };
      if (data.error) msg = data.error;
    } catch {
      const text = await resp.text();
      if (text) msg = text;
    }
    throw new Error(msg);
  }
  return (await resp.json()) as T;
}

export interface ClientAuthConfig {
  inviteCodeRequired: boolean;
  maxMessageChars: number;
  maxFileSizeMb: number;
  dailyMessagesPerUser: number;
  dailyUploadsPerUser: number;
}

export async function fetchClientAuthConfig(): Promise<ClientAuthConfig> {
  const resp = await fetch(`${API_BASE}/api/auth/client/config`);
  return parseJson<ClientAuthConfig>(resp);
}

export async function loginClient(
  email: string,
  password: string
): Promise<ClientSession> {
  const resp = await fetch(`${API_BASE}/api/auth/client/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return parseJson<ClientSession>(resp);
}

export async function registerClient(input: {
  email: string;
  password: string;
  fullName: string;
  dni?: string;
  phone?: string;
  inviteCode?: string;
}): Promise<ClientSession> {
  const resp = await fetch(`${API_BASE}/api/auth/client/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return parseJson<ClientSession>(resp);
}

export async function fetchMotorbikes(token: string): Promise<Motorbike[]> {
  const resp = await fetch(`${API_BASE}/api/motorbikes?onlyInStock=true`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJson<Motorbike[]>(resp);
}

export async function sendChatMessage(
  token: string,
  chatId: string,
  userMessage: string,
  file?: File
): Promise<ChatGatewayResponse> {
  if (file) {
    const form = new FormData();
    form.append("chat_id", chatId);
    if (userMessage.trim()) {
      form.append("user_message", userMessage.trim());
    }
    form.append("file", file, file.name);
    const resp = await fetch(`${API_BASE}/api/chat`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    });
    return parseJson<ChatGatewayResponse>(resp);
  }

  const resp = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ chat_id: chatId, user_message: userMessage.trim() }),
  });
  return parseJson<ChatGatewayResponse>(resp);
}

export interface StreamDonePayload {
  chat_id: string;
  route?: string;
  reply: string;
  blocked?: boolean;
  sales_lead_code?: string | null;
  conversation_completed?: boolean;
}

export interface StreamHandlers {
  onStatus?: (text: string) => void;
  onToken?: (delta: string) => void;
  onDone?: (payload: StreamDonePayload) => void;
  onError?: (error: string) => void;
}

export async function streamChatMessage(
  token: string,
  chatId: string,
  userMessage: string,
  handlers: StreamHandlers
): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ chat_id: chatId, user_message: userMessage.trim() }),
  });

  if (!resp.ok || !resp.body) {
    let msg = `HTTP ${resp.status}`;
    try {
      const data = (await resp.json()) as { error?: string };
      if (data.error) msg = data.error;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const processBlock = (block: string) => {
    let eventName = "message";
    const dataLines: string[] = [];
    for (const rawLine of block.split(/\r?\n/)) {
      if (rawLine.startsWith("event:")) {
        eventName = rawLine.slice("event:".length).trim();
      } else if (rawLine.startsWith("data:")) {
        dataLines.push(rawLine.slice("data:".length).trimStart());
      }
    }
    if (dataLines.length === 0) return;
    const rawData = dataLines.join("\n");
    try {
      const parsed = JSON.parse(rawData) as Record<string, unknown>;
      if (eventName === "status" && typeof parsed.text === "string") {
        handlers.onStatus?.(parsed.text);
      } else if (eventName === "token" && typeof parsed.delta === "string") {
        handlers.onToken?.(parsed.delta);
      } else if (eventName === "done") {
        handlers.onDone?.(parsed as unknown as StreamDonePayload);
      } else if (eventName === "error") {
        handlers.onError?.(
          typeof parsed.error === "string" ? parsed.error : "Error en streaming"
        );
      }
    } catch {
      // ignore malformed chunk
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split(/\r?\n\r?\n/);
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      if (part.trim()) processBlock(part);
    }
  }
  if (buffer.trim()) {
    processBlock(buffer);
  }
}

export function getStreamUrl(chatId: string, token: string): string {
  return `${API_BASE}/api/chat/${encodeURIComponent(chatId)}/stream?token=${encodeURIComponent(token)}`;
}

export function formatArs(value: number): string {
  return new Intl.NumberFormat("es-AR", {
    style: "currency",
    currency: "ARS",
    maximumFractionDigits: 0,
  }).format(value);
}
