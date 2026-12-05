import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  ExternalLink,
  FileText,
  Image as ImageIcon,
  Loader2,
  LogOut,
  MessageSquare,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  User,
  XCircle,
} from "lucide-react";

import {
  fetchBitacoraDetail,
  fetchBitacoraEntries,
  formatArs,
  reviewBitacoraEntry,
} from "../services/closerApi";
import type { BitacoraEntry, CloserSession } from "../types/closer";
import { MarkdownMessage } from "./MarkdownMessage";

interface CloserBitacoraProps {
  session: CloserSession;
  onLogout: () => void;
}

const STATUS_TABS = [
  { key: "PENDING_HUMAN_REVIEW", label: "Pendientes" },
  { key: "APPROVED_BY_HUMAN", label: "Aprobadas" },
  { key: "REJECTED_BY_HUMAN", label: "Rechazadas" },
  { key: "", label: "Todas" },
] as const;

const STATUS_BADGE: Record<string, { label: string; className: string }> = {
  PENDING_HUMAN_REVIEW: {
    label: "Pendiente",
    className: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  },
  APPROVED_BY_HUMAN: {
    label: "Aprobada",
    className: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  },
  REJECTED_BY_HUMAN: {
    label: "Rechazada",
    className: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  },
};

function isPdf(url?: string | null): boolean {
  return Boolean(url && url.toLowerCase().includes(".pdf"));
}

export function CloserBitacora({ session, onLogout }: CloserBitacoraProps) {
  const [statusFilter, setStatusFilter] = useState<string>("PENDING_HUMAN_REVIEW");
  const [entries, setEntries] = useState<BitacoraEntry[]>([]);
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [detail, setDetail] = useState<BitacoraEntry | null>(null);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [humanNotes, setHumanNotes] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(
    async (silent = false) => {
      if (!silent) {
        setLoadingList(true);
        setError(null);
      }
      try {
        const data = await fetchBitacoraEntries(
          session.token,
          statusFilter || undefined
        );
        setEntries(data);
        setError(null);
        setSelectedCode((prev) => {
          if (data.length === 0) return null;
          if (prev && data.some((e) => e.code === prev)) return prev;
          return data[0].code;
        });
        if (data.length === 0) {
          setDetail(null);
        }
      } catch (err) {
        if (!silent) {
          setError(err instanceof Error ? err.message : "Error cargando bitácora");
        }
      } finally {
        if (!silent) setLoadingList(false);
      }
    },
    [session.token, statusFilter]
  );

  useEffect(() => {
    void loadList(false);
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void loadList(true);
      }
    }, 10_000);
    return () => window.clearInterval(id);
  }, [loadList]);

  useEffect(() => {
    if (!selectedCode) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setLoadingDetail(true);
    fetchBitacoraDetail(session.token, selectedCode)
      .then((d) => {
        if (!cancelled) setDetail(d);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Error cargando detalle");
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingDetail(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedCode, session.token]);

  const handleReview = async (decision: "APPROVE" | "REJECT") => {
    if (!detail || reviewing) return;
    setReviewing(true);
    setError(null);
    try {
      const updated = await reviewBitacoraEntry(
        session.token,
        detail.code,
        decision,
        humanNotes.trim()
      );
      setDetail((prev) => (prev ? { ...prev, ...updated } : updated));
      setHumanNotes("");
      await loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error registrando decisión");
    } finally {
      setReviewing(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="flex h-16 items-center justify-between border-b border-slate-800 bg-slate-950/90 px-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-500/20 text-amber-400">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-sm font-bold text-white">
              Motobike · Bitácora Closers (HITL)
            </h1>
            <p className="text-[11px] text-slate-400">
              {session.user.fullName} ({session.user.role}) · {session.user.email}
            </p>
          </div>
        </div>

        <button
          onClick={onLogout}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:text-white"
        >
          <LogOut className="h-3.5 w-3.5" />
          Cerrar sesión
        </button>
      </header>

      <div className="grid h-[calc(100vh-4rem)] grid-cols-1 gap-4 p-4 lg:grid-cols-12">
        {/* Lista de Fichas */}
        <aside className="flex flex-col overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/60 p-4 lg:col-span-4">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ClipboardList className="h-5 w-5 text-amber-400" />
              <h2 className="font-semibold text-slate-100">Oportunidades</h2>
            </div>
            <button
              onClick={() => void loadList()}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-300 hover:bg-slate-700"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loadingList ? "animate-spin" : ""}`} />
              Actualizar
            </button>
          </div>

          <div className="mb-3 grid grid-cols-4 gap-1 rounded-xl bg-slate-950 p-1">
            {STATUS_TABS.map((t) => (
              <button
                key={t.key || "all"}
                onClick={() => setStatusFilter(t.key)}
                className={`rounded-lg px-2 py-1.5 text-xs font-medium transition ${
                  statusFilter === t.key
                    ? "bg-slate-800 text-white"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {error && (
            <div className="mb-3 rounded-xl border border-rose-500/40 bg-rose-950/40 p-2.5 text-xs text-rose-200">
              {error}
            </div>
          )}

          <div className="flex-1 space-y-2 overflow-y-auto pr-1">
            {loadingList && entries.length === 0 ? (
              <div className="flex justify-center py-12 text-slate-400">
                <Loader2 className="h-5 w-5 animate-spin" />
              </div>
            ) : entries.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-800 p-6 text-center text-xs text-slate-500">
                Sin fichas en este estado.
              </div>
            ) : (
              entries.map((item) => {
                const badge = STATUS_BADGE[item.status] ?? {
                  label: item.status,
                  className: "bg-slate-800 text-slate-300 border-slate-700",
                };
                return (
                  <button
                    key={item.code}
                    onClick={() => setSelectedCode(item.code)}
                    className={`w-full rounded-xl border p-3 text-left transition ${
                      item.code === selectedCode
                        ? "border-amber-400/60 bg-slate-800/80"
                        : "border-slate-800 bg-slate-950/60 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-amber-300">
                        {item.code}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badge.className}`}
                      >
                        {badge.label}
                      </span>
                    </div>
                    <p className="mt-1.5 text-sm font-semibold text-white">
                      {item.customer_name || "Cliente sin nombre"}
                    </p>
                    <p className="text-xs text-slate-400">{item.motorbike_label}</p>
                    <div className="mt-2 flex items-center justify-between text-xs">
                      <span className="font-semibold text-emerald-400">
                        {item.monthly_installment_ars
                          ? `${item.installments}x ${formatArs(item.monthly_installment_ars)}`
                          : formatArs(item.on_road_price_ars ?? item.list_price_ars)}
                      </span>
                      {item.document_s3_url && (
                        <span className="inline-flex items-center gap-1 text-[11px] text-sky-300">
                          <FileText className="h-3 w-3" />
                          S3
                        </span>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </aside>

        {/* Detalle Completo */}
        <section className="flex flex-col overflow-y-auto rounded-2xl border border-slate-800 bg-slate-900/60 p-5 lg:col-span-8">
          {loadingDetail ? (
            <div className="flex flex-1 items-center justify-center gap-2 text-sm text-slate-400">
              <Loader2 className="h-5 w-5 animate-spin text-amber-400" />
              Cargando resumen IA, chat y archivo precargado de S3...
            </div>
          ) : !detail ? (
            <div className="flex flex-1 flex-col items-center justify-center text-center text-slate-500">
              <ClipboardList className="mb-3 h-10 w-10 text-slate-700" />
              <p className="text-sm">Seleccioná una oportunidad para revisar y cerrar</p>
            </div>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-lg font-bold text-amber-300">
                      {detail.code}
                    </span>
                    {detail.stock_reserved && (
                      <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
                        Stock reservado (1 u.)
                      </span>
                    )}
                  </div>
                  <h3 className="mt-1 text-xl font-bold text-white">
                    {detail.motorbike_label}
                  </h3>
                </div>
                <div className="text-right">
                  <p className="text-xs text-slate-400">Precio puesta en calle</p>
                  <p className="text-2xl font-bold text-emerald-400">
                    {formatArs(detail.on_road_price_ars ?? detail.list_price_ars)}
                  </p>
                </div>
              </div>

              {detail.ai_summary && (
                <div className="rounded-2xl border border-indigo-500/30 bg-indigo-950/25 p-4">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Sparkles className="h-4 w-4 text-indigo-400" />
                      <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-300">
                        Resumen Ejecutivo IA
                      </h4>
                    </div>
                    <span className="rounded-full bg-indigo-500/20 px-2.5 py-0.5 text-[11px] font-bold text-indigo-200">
                      {detail.ai_summary.recommended_action}
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-white">
                    {detail.ai_summary.headline}
                  </p>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-200">
                    {detail.ai_summary.bullet_points.map((bp, i) => (
                      <li key={i}>{bp}</li>
                    ))}
                  </ul>
                  {detail.ai_summary.risk_flags.length > 0 && (
                    <div className="mt-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-2.5">
                      <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-300">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        Alertas:
                      </div>
                      <ul className="mt-1 list-disc pl-5 text-xs text-amber-200">
                        {detail.ai_summary.risk_flags.map((rf, i) => (
                          <li key={i}>{rf}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-xs">
                  <div className="mb-2.5 flex items-center gap-2 font-bold uppercase tracking-wider text-slate-400">
                    <User className="h-4 w-4 text-sky-400" />
                    Datos del Cliente
                  </div>
                  <dl className="space-y-1.5">
                    <div className="flex justify-between">
                      <dt className="text-slate-400">Nombre:</dt>
                      <dd className="font-semibold text-white">{detail.customer_name || "—"}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-400">DNI:</dt>
                      <dd className="font-mono font-semibold text-white">{detail.customer_dni || "—"}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-400">Contacto:</dt>
                      <dd>{detail.customer_contact || "—"}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-400">Sueldo neto (Vision):</dt>
                      <dd className="font-semibold text-emerald-300">
                        {formatArs(detail.net_salary_ars)}
                      </dd>
                    </div>
                  </dl>
                  {detail.observations && (
                    <p className="mt-3 rounded-lg bg-slate-900 p-2 text-slate-300">
                      {detail.observations}
                    </p>
                  )}
                </div>

                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-xs">
                  <div className="mb-2.5 font-bold uppercase tracking-wider text-slate-400">
                    Financiación & Patentamiento
                  </div>
                  <dl className="space-y-1.5">
                    <div className="flex justify-between">
                      <dt className="text-slate-400">Precio lista:</dt>
                      <dd>{formatArs(detail.list_price_ars)}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-400">Patentamiento + form.:</dt>
                      <dd>{formatArs(detail.registration_total_ars)}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-slate-400">Cuotas:</dt>
                      <dd>
                        {detail.monthly_installment_ars
                          ? `${detail.installments}x ${formatArs(detail.monthly_installment_ars)}`
                          : "Contado"}
                      </dd>
                    </div>
                    <div className="flex justify-between border-t border-slate-800 pt-1.5">
                      <dt className="font-semibold text-slate-200">En mano al retirar:</dt>
                      <dd className="font-bold text-amber-300">
                        {formatArs(detail.total_cash_upfront_ars)}
                      </dd>
                    </div>
                  </dl>
                </div>
              </div>

              {/* Visor S3 precargado */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-400">
                    <ImageIcon className="h-4 w-4 text-sky-400" />
                    Archivo del Cliente (S3 / MinIO prefirmado)
                  </div>
                  {detail.document_presigned_url && (
                    <a
                      href={detail.document_presigned_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-sky-400 hover:text-sky-300"
                    >
                      Abrir original
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                </div>
                {detail.document_presigned_url ? (
                  isPdf(detail.document_s3_url) ? (
                    <iframe
                      src={detail.document_presigned_url}
                      title="Documento S3"
                      className="h-80 w-full rounded-lg border border-slate-800 bg-white"
                    />
                  ) : (
                    <img
                      src={detail.document_presigned_url}
                      alt="Archivo del cliente"
                      className="max-h-80 rounded-lg border border-slate-800 object-contain"
                    />
                  )
                ) : (
                  <p className="text-xs text-slate-500">Sin archivo adjunto en S3.</p>
                )}
              </div>

              {/* Historial del Chat */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                <div className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-400">
                  <MessageSquare className="h-4 w-4 text-emerald-400" />
                  Chat Completo ({detail.messages.length} mensajes)
                </div>
                <div className="max-h-60 space-y-2 overflow-y-auto pr-1">
                  {detail.messages.length === 0 ? (
                    <p className="text-xs text-slate-500">Sin mensajes registrados.</p>
                  ) : (
                    detail.messages.map((m, i) => (
                      <div
                        key={i}
                        className={`rounded-lg px-3 py-2 text-xs ${
                          m.role === "user"
                            ? "bg-emerald-950/50 text-emerald-100"
                            : "bg-slate-900 text-slate-200"
                        }`}
                      >
                        <strong className="mb-1 block uppercase text-slate-400">
                          {m.role === "user" ? "Cliente" : "IA"}
                        </strong>
                        {m.role === "user" ? (
                          <span className="whitespace-pre-wrap">{m.content}</span>
                        ) : (
                          <MarkdownMessage content={m.content} />
                        )}
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Cierre Humano */}
              {detail.status === "PENDING_HUMAN_REVIEW" ? (
                <div className="rounded-2xl border border-amber-500/30 bg-amber-950/20 p-4">
                  <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-amber-300">
                    Decisión de Cierre (firmada como {session.user.fullName})
                  </h4>
                  <input
                    type="text"
                    value={humanNotes}
                    onChange={(e) => setHumanNotes(e.target.value)}
                    placeholder="Notas del closer (ej: Boleta verificada, turno coordinado)"
                    className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white focus:border-amber-400 focus:outline-none"
                  />
                  <div className="mt-3 flex flex-wrap gap-2.5">
                    <button
                      disabled={reviewing}
                      onClick={() => void handleReview("APPROVE")}
                      className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      Aprobar y cerrar venta
                    </button>
                    <button
                      disabled={reviewing}
                      onClick={() => void handleReview("REJECT")}
                      className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-500 disabled:opacity-40"
                    >
                      <XCircle className="h-4 w-4" />
                      Rechazar y devolver stock (+1)
                    </button>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-300">
                  Resuelto por <strong className="text-white">{detail.reviewed_by || "—"}</strong>
                  {detail.human_notes ? ` · "${detail.human_notes}"` : ""}
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
