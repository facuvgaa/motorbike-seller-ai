import { useEffect, useState, type FormEvent } from "react";
import {
  Bike,
  CreditCard,
  KeyRound,
  Loader2,
  Lock,
  Mail,
  Phone,
  User,
} from "lucide-react";

import {
  fetchClientAuthConfig,
  loginClient,
  registerClient,
  type ClientAuthConfig,
} from "../services/clientApi";
import type { ClientSession } from "../types/client";

interface ClientAuthPageProps {
  onAuthenticated: (session: ClientSession) => void;
}

export function ClientAuthPage({ onAuthenticated }: ClientAuthPageProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [dni, setDni] = useState("");
  const [phone, setPhone] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [authConfig, setAuthConfig] = useState<ClientAuthConfig | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchClientAuthConfig()
      .then(setAuthConfig)
      .catch(() => {
        // Si falla la consulta de config, el form sigue operando normalmente
      });
  }, []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const session =
        mode === "login"
          ? await loginClient(email, password)
          : await registerClient({
              email,
              password,
              fullName,
              dni: dni || undefined,
              phone: phone || undefined,
              inviteCode: inviteCode.trim() || undefined,
            });
      onAuthenticated(session);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error de autenticación");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <div className="w-full max-w-md rounded-3xl border border-slate-800 bg-slate-900/80 p-7 shadow-2xl">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-400/15 text-indigo-300">
            <Bike className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-white">Motobike Concesionaria</h1>
          <p className="mt-1 text-xs text-slate-400">
            Ingresá para chatear con nuestro asesor IA, ver motos y cotizar financiación
          </p>
        </div>

        <div className="mb-5 grid grid-cols-2 gap-1 rounded-xl bg-slate-950 p-1">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
            className={`rounded-lg py-2 text-xs font-semibold transition ${
              mode === "login"
                ? "bg-indigo-500/85 text-white"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Iniciar sesión
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setError(null);
            }}
            className={`rounded-lg py-2 text-xs font-semibold transition ${
              mode === "register"
                ? "bg-indigo-500/85 text-white"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Crear cuenta
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === "register" && (
            <>
              {authConfig?.inviteCodeRequired && (
                <div className="relative">
                  <KeyRound className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-amber-400" />
                  <input
                    required
                    type="text"
                    value={inviteCode}
                    onChange={(e) => setInviteCode(e.target.value)}
                    placeholder="Código de invitación (Beta privada)"
                    className="w-full rounded-xl border border-amber-500/50 bg-slate-950 py-2.5 pr-4 pl-10 text-sm text-white placeholder-slate-400 focus:border-amber-400 focus:outline-none"
                  />
                </div>
              )}
              <div className="relative">
                <User className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-500" />
                <input
                  required
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Nombre completo"
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2.5 pr-4 pl-10 text-sm text-white placeholder-slate-500 focus:border-indigo-400/70 focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <div className="relative">
                  <CreditCard className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-500" />
                  <input
                    type="text"
                    value={dni}
                    onChange={(e) => setDni(e.target.value)}
                    placeholder="DNI (opcional)"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2.5 pr-3 pl-10 text-sm text-white placeholder-slate-500 focus:border-indigo-400/70 focus:outline-none"
                  />
                </div>
                <div className="relative">
                  <Phone className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-500" />
                  <input
                    type="text"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="WhatsApp"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2.5 pr-3 pl-10 text-sm text-white placeholder-slate-500 focus:border-indigo-400/70 focus:outline-none"
                  />
                </div>
              </div>
            </>
          )}

          <div className="relative">
            <Mail className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-500" />
            <input
              required
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="tu@email.com"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2.5 pr-4 pl-10 text-sm text-white placeholder-slate-500 focus:border-indigo-400/70 focus:outline-none"
            />
          </div>

          <div className="relative">
            <Lock className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-500" />
            <input
              required
              minLength={6}
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Contraseña (mín. 6 caracteres)"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2.5 pr-4 pl-10 text-sm text-white placeholder-slate-500 focus:border-indigo-400/70 focus:outline-none"
            />
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-3.5 py-2 text-xs text-rose-200">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-500/90 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-400 disabled:opacity-50"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {mode === "login" ? "Entrar al chat" : "Crear cuenta y entrar"}
          </button>
        </form>
      </div>
    </div>
  );
}
