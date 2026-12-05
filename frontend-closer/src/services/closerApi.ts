import type { BitacoraEntry, CloserSession } from "../types/closer";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
const STORAGE_KEY = "motobike_closer_session";

export function loadCloserSession(): CloserSession | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as CloserSession) : null;
  } catch {
    return null;
  }
}

export function saveCloserSession(session: CloserSession | null): void {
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

export async function loginCloser(
  email: string,
  password: string
): Promise<CloserSession> {
  const resp = await fetch(`${API_BASE}/api/auth/closer/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return parseJson<CloserSession>(resp);
}

export async function fetchBitacoraEntries(
  token: string,
  status?: string
): Promise<BitacoraEntry[]> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  const resp = await fetch(`${API_BASE}/api/bitacora${qs}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJson<BitacoraEntry[]>(resp);
}

export async function fetchBitacoraDetail(
  token: string,
  code: string
): Promise<BitacoraEntry> {
  const resp = await fetch(
    `${API_BASE}/api/bitacora/${encodeURIComponent(code)}?include_ai_summary=true`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  return parseJson<BitacoraEntry>(resp);
}

export async function reviewBitacoraEntry(
  token: string,
  code: string,
  decision: "APPROVE" | "REJECT",
  humanNotes: string
): Promise<BitacoraEntry> {
  const resp = await fetch(
    `${API_BASE}/api/bitacora/${encodeURIComponent(code)}/review`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        decision,
        human_notes: humanNotes || undefined,
      }),
    }
  );
  return parseJson<BitacoraEntry>(resp);
}

export function formatArs(value?: number | null): string {
  if (value == null) return "—";
  return new Intl.NumberFormat("es-AR", {
    style: "currency",
    currency: "ARS",
    maximumFractionDigits: 2,
  }).format(value);
}
