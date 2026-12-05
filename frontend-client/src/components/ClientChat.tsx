import { useEffect, useRef, useState } from "react";
import {
  Bike,
  FileText,
  Loader2,
  LogOut,
  Paperclip,
  Send,
  ShieldAlert,
  Sparkles,
  X,
} from "lucide-react";

import {
  fetchMotorbikes,
  getStreamUrl,
  sendChatMessage,
  streamChatMessage,
} from "../services/clientApi";
import type {
  ClientSession,
  IntentRoute,
  Motorbike,
  SseSellReply,
  UiChatMessage,
} from "../types/client";
import { MarkdownMessage } from "./MarkdownMessage";
import { MotoCardsDeck } from "./MotoCardsDeck";

interface ClientChatProps {
  session: ClientSession;
  onLogout: () => void;
}

export function ClientChat({ session, onLogout }: ClientChatProps) {
  const [chatId] = useState(
    () => `chat-${session.user.id.slice(0, 6)}-${Math.random().toString(36).slice(2, 6)}`
  );
  const [bikes, setBikes] = useState<Motorbike[]>([]);
  const [messages, setMessages] = useState<UiChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [sending, setSending] = useState(false);
  const [awaitingVision, setAwaitingVision] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  // Carga inicial del catálogo real + mensaje de bienvenida con tarjetas interactivas
  useEffect(() => {
    fetchMotorbikes(session.token)
      .then((list) => {
        setBikes(list);
        setMessages([
          {
            id: "welcome",
            role: "assistant",
            content: `¡Hola ${session.user.fullName}! Estas son las motos disponibles hoy. Tocá cualquier tarjeta para cotizar en cuotas o adjuntá tu boleta de sueldo (PDF/foto) o DNI acá mismo.`,
            motorbikes: list,
            timestamp: new Date().toLocaleTimeString("es-AR", {
              hour: "2-digit",
              minute: "2-digit",
            }),
          },
        ]);
      })
      .catch(() => {
        setMessages([
          {
            id: "welcome",
            role: "assistant",
            content: `¡Hola ${session.user.fullName}! Contame qué moto buscás o adjuntá tu boleta de sueldo (PDF/foto) para calcular tu financiación.`,
            timestamp: new Date().toLocaleTimeString("es-AR", {
              hour: "2-digit",
              minute: "2-digit",
            }),
          },
        ]);
      });
  }, [session]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, awaitingVision]);

  const animateReveal = (
    messageId: string,
    fullText: string,
    meta?: Partial<UiChatMessage>
  ) => {
    const tokens = fullText.match(/\S+\s*/g) ?? [fullText];
    let idx = 0;
    const step = () => {
      idx = Math.min(idx + 2, tokens.length);
      const slice = tokens.slice(0, idx).join("");
      const finished = idx >= tokens.length;
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId
            ? {
                ...m,
                ...(finished ? meta : {}),
                content: finished ? fullText : slice,
                streaming: !finished,
                statusText: undefined,
              }
            : m
        )
      );
      if (!finished) {
        window.setTimeout(step, 18);
      }
    };
    window.setTimeout(step, 15);
  };

  // Stream SSE autenticado con Client JWT para respuestas async (status + tokens en vivo + reply) desde vision + Kafka
  useEffect(() => {
    const source = new EventSource(getStreamUrl(chatId, session.token));
    let activeAsyncId: string | null = null;
    let receivedAsyncToken = false;

    const ensureAsyncBubble = (initialStatus?: string): string => {
      if (activeAsyncId) return activeAsyncId;
      const newId = crypto.randomUUID();
      activeAsyncId = newId;
      receivedAsyncToken = false;
      setAwaitingVision(false);
      setMessages((prev) => [
        ...prev,
        {
          id: newId,
          role: "assistant",
          content: "",
          route: "COTIZACION",
          streaming: true,
          statusText: initialStatus,
          timestamp: new Date().toLocaleTimeString("es-AR", {
            hour: "2-digit",
            minute: "2-digit",
          }),
        },
      ]);
      return newId;
    };

    source.addEventListener("status", (evt) => {
      try {
        const data = JSON.parse((evt as MessageEvent).data) as { text?: string };
        if (!data.text) return;
        const targetId = ensureAsyncBubble(data.text);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === targetId
              ? {
                  ...m,
                  content: receivedAsyncToken ? m.content : "",
                  statusText: data.text,
                }
              : m
          )
        );
      } catch {
        // Ignorar
      }
    });

    source.addEventListener("token", (evt) => {
      try {
        const data = JSON.parse((evt as MessageEvent).data) as { delta?: string };
        if (!data.delta) return;
        const targetId = ensureAsyncBubble();
        receivedAsyncToken = true;
        setMessages((prev) =>
          prev.map((m) =>
            m.id === targetId
              ? {
                  ...m,
                  content: m.content + data.delta,
                  statusText: undefined,
                }
              : m
          )
        );
      } catch {
        // Ignorar
      }
    });

    source.addEventListener("reply", (evt) => {
      try {
        const data = JSON.parse((evt as MessageEvent).data) as SseSellReply;
        setAwaitingVision(false);
        const finalTs = new Date().toLocaleTimeString("es-AR", {
          hour: "2-digit",
          minute: "2-digit",
        });

        if (activeAsyncId && receivedAsyncToken) {
          const doneId = activeAsyncId;
          activeAsyncId = null;
          receivedAsyncToken = false;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === doneId
                ? {
                    ...m,
                    content: data.reply || m.content,
                    salesLeadCode: data.sales_lead_code,
                    streaming: false,
                    statusText: undefined,
                    timestamp: finalTs,
                  }
                : m
            )
          );
        } else {
          const msgId = activeAsyncId ?? crypto.randomUUID();
          const alreadyExists = activeAsyncId !== null;
          activeAsyncId = null;
          receivedAsyncToken = false;
          if (!alreadyExists) {
            setMessages((prev) => [
              ...prev,
              {
                id: msgId,
                role: "assistant",
                content: "",
                route: "COTIZACION",
                streaming: true,
                timestamp: finalTs,
              },
            ]);
          }
          animateReveal(msgId, data.reply, {
            salesLeadCode: data.sales_lead_code,
            timestamp: finalTs,
          });
        }
      } catch {
        // Ignorar
      }
    });
    return () => source.close();
  }, [chatId, session.token]);

  const sendMessage = async (overrideText?: string) => {
    const text = (overrideText ?? input).trim();
    const fileToSend = overrideText ? undefined : (selectedFile ?? undefined);
    if ((!text && !fileToSend) || sending) return;

    const nowTs = new Date().toLocaleTimeString("es-AR", {
      hour: "2-digit",
      minute: "2-digit",
    });

    setError(null);
    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        role: "user",
        content: text || `[Archivo adjunto: ${fileToSend?.name}]`,
        fileName: fileToSend?.name,
        timestamp: nowTs,
      },
    ]);

    if (!overrideText) {
      setInput("");
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }

    setSending(true);
    try {
      // Adjunto (PDF / foto): va por el pipeline async multipart -> vision -> Kafka -> SSE
      if (fileToSend) {
        const resp = await sendChatMessage(session.token, chatId, text, fileToSend);
        if (resp.asyncPending) setAwaitingVision(true);
        setMessages((prev) => [
          ...prev,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            content: resp.reply,
            route: resp.route,
            blocked: resp.blocked,
            salesLeadCode: resp.salesLeadCode,
            timestamp: new Date().toLocaleTimeString("es-AR", {
              hour: "2-digit",
              minute: "2-digit",
            }),
          },
        ]);
        return;
      }

      // Mensaje de texto: streaming SSE real token a token desde Bedrock Mantle -> sell_ai -> gateway
      const assistantId = crypto.randomUUID();
      let receivedAnyToken = false;
      setMessages((prev) => [
        ...prev,
        {
          id: assistantId,
          role: "assistant",
          content: "",
          streaming: true,
          statusText: "Pensando...",
          timestamp: nowTs,
        },
      ]);

      await streamChatMessage(session.token, chatId, text, {
        onStatus: (statusText) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: receivedAnyToken ? m.content : "",
                    statusText,
                  }
                : m
            )
          );
        },
        onToken: (delta) => {
          receivedAnyToken = true;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: m.content + delta,
                    statusText: undefined,
                  }
                : m
            )
          );
        },
        onDone: (payload) => {
          const finalTs = new Date().toLocaleTimeString("es-AR", {
            hour: "2-digit",
            minute: "2-digit",
          });
          if (!receivedAnyToken && payload.reply) {
            // Respuestas estáticas o guardrails: efecto reveal rápido
            animateReveal(assistantId, payload.reply, {
              route: (payload.route as IntentRoute | undefined) ?? "COTIZACION",
              blocked: payload.blocked,
              salesLeadCode: payload.sales_lead_code,
              timestamp: finalTs,
            });
          } else {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      content: payload.reply || m.content,
                      route: (payload.route as IntentRoute | undefined) ?? "COTIZACION",
                      blocked: payload.blocked,
                      salesLeadCode: payload.sales_lead_code,
                      streaming: false,
                      statusText: undefined,
                      timestamp: finalTs,
                    }
                  : m
              )
            );
          }
        },
        onError: (errMsg) => {
          setError(errMsg);
          setMessages((prev) => prev.filter((m) => m.id !== assistantId || m.content.length > 0));
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error enviando mensaje");
    } finally {
      setSending(false);
    }
  };

  const showCatalogCards = () => {
    if (bikes.length === 0) return;
    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        role: "assistant",
        content: "Acá tenés las motos disponibles en stock:",
        motorbikes: bikes,
        timestamp: new Date().toLocaleTimeString("es-AR", {
          hour: "2-digit",
          minute: "2-digit",
        }),
      },
    ]);
  };

  return (
    <div className="flex h-screen flex-col bg-slate-950 text-slate-100">
      {/* Header limpio exclusivo de Cliente */}
      <header className="flex h-16 shrink-0 items-center justify-between border-b border-slate-800 bg-slate-950/90 px-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-400/15 text-indigo-300">
            <Bike className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-sm font-bold text-white">Motobike · Asesor Virtual</h1>
            <p className="text-[11px] text-slate-400">
              Conectado como <strong className="text-slate-200">{session.user.fullName}</strong>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={showCatalogCards}
            className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-400/25 bg-indigo-500/10 px-3 py-1.5 text-xs font-medium text-indigo-200 transition hover:border-indigo-400/50 hover:bg-indigo-500/20"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Ver motos
          </button>
          <button
            type="button"
            onClick={onLogout}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-400 hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" />
            Salir
          </button>
        </div>
      </header>

      {/* Flujo único de Chat con Tarjetas Interactivas */}
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col overflow-hidden">
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {messages.map((msg) => {
            const isUser = msg.role === "user";
            return (
              <div
                key={msg.id}
                className={`flex ${isUser ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`${
                    msg.motorbikes ? "w-full" : "max-w-[85%]"
                  } rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    isUser
                      ? "border border-indigo-400/30 bg-indigo-500/25 text-white shadow-sm"
                      : msg.blocked
                      ? "border border-rose-400/35 bg-rose-950/35 text-rose-100"
                      : "border border-slate-800/80 bg-slate-900/80 text-slate-100"
                  }`}
                >
                  {msg.blocked && (
                    <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-rose-300">
                      <ShieldAlert className="h-3.5 w-3.5" />
                      Consulta bloqueada por seguridad
                    </div>
                  )}

                  {msg.fileName && (
                    <div className="mb-1.5 inline-flex items-center gap-1.5 rounded-lg bg-black/20 px-2.5 py-1 text-xs">
                      <FileText className="h-3.5 w-3.5" />
                      <span>{msg.fileName}</span>
                    </div>
                  )}

                  {isUser ? (
                    <p className="whitespace-pre-wrap">{msg.content}</p>
                  ) : (
                    <div>
                      {msg.statusText && !msg.content && (
                        <div className="flex items-center gap-2 text-xs text-indigo-300">
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          <span>{msg.statusText}</span>
                        </div>
                      )}
                      {msg.content && <MarkdownMessage content={msg.content} />}
                      {msg.streaming && msg.content && (
                        <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-indigo-300 align-middle" />
                      )}
                    </div>
                  )}

                  {msg.motorbikes && (
                    <MotoCardsDeck
                      bikes={msg.motorbikes}
                      onQuickAction={(prompt) => void sendMessage(prompt)}
                    />
                  )}

                  {msg.salesLeadCode && (
                    <div className="mt-3 rounded-xl border border-indigo-400/30 bg-indigo-500/10 p-3">
                      <p className="text-[11px] uppercase tracking-wider text-indigo-200">
                        Solicitud registrada — un asesor se pondrá en contacto
                      </p>
                      <p className="mt-0.5 font-mono text-sm font-bold text-white">
                        Código de seguimiento: {msg.salesLeadCode}
                      </p>
                    </div>
                  )}

                  <p
                    className={`mt-1.5 text-right text-[10px] ${
                      isUser ? "text-indigo-200/70" : "text-slate-500"
                    }`}
                  >
                    {msg.timestamp}
                  </p>
                </div>
              </div>
            );
          })}

          {awaitingVision && (
            <div className="flex items-center gap-2 text-xs text-indigo-300">
              <Loader2 className="h-4 w-4 animate-spin" />
              Analizando tu documento y preparando tu cotización...
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-2.5 text-xs text-rose-200">
              {error}
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div className="border-t border-slate-800 bg-slate-950 p-3">
          {selectedFile && (
            <div className="mb-2 inline-flex items-center gap-2 rounded-lg border border-indigo-400/30 bg-indigo-500/10 px-3 py-1.5 text-xs text-indigo-200">
              <FileText className="h-3.5 w-3.5" />
              <span className="max-w-xs truncate">{selectedFile.name}</span>
              <button
                type="button"
                onClick={() => {
                  setSelectedFile(null);
                  if (fileInputRef.current) fileInputRef.current.value = "";
                }}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <div className="flex items-center gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp,application/pdf"
              className="hidden"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-slate-700/80 bg-slate-900 text-slate-300 transition hover:border-indigo-400/50 hover:text-indigo-200"
              title="Adjuntar boleta de sueldo (PDF), DNI o foto de moto"
            >
              <Paperclip className="h-5 w-5" />
            </button>

            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void sendMessage();
                }
              }}
              placeholder="Preguntá por una moto, cuotas o adjuntá tu boleta de sueldo PDF..."
              className="h-11 flex-1 rounded-xl border border-slate-700/80 bg-slate-900 px-4 text-sm text-white placeholder-slate-500 focus:border-indigo-400/70 focus:outline-none"
            />

            <button
              type="button"
              disabled={sending || (!input.trim() && !selectedFile)}
              onClick={() => void sendMessage()}
              className="inline-flex h-11 items-center gap-2 rounded-xl bg-indigo-500/90 px-4 text-sm font-semibold text-white transition hover:bg-indigo-400 disabled:opacity-40"
            >
              {sending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
              Enviar
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
