import { Bike, Calculator, CheckCircle2, Gauge } from "lucide-react";

import { formatArs } from "../services/clientApi";
import type { Motorbike } from "../types/client";

interface MotoCardsDeckProps {
  bikes: Motorbike[];
  onQuickAction: (prompt: string) => void;
}

const CATEGORY_ACCENT: Record<string, string> = {
  CUB: "from-sky-500/20 to-cyan-500/5 border-sky-500/30 text-sky-300",
  STREET: "from-emerald-500/20 to-teal-500/5 border-emerald-500/30 text-emerald-300",
  ON_OFF: "from-amber-500/20 to-orange-500/5 border-amber-500/30 text-amber-300",
  NAKED: "from-fuchsia-500/20 to-purple-500/5 border-fuchsia-500/30 text-fuchsia-300",
};

export function MotoCardsDeck({ bikes, onQuickAction }: MotoCardsDeckProps) {
  if (bikes.length === 0) return null;

  return (
    <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {bikes.map((bike) => {
        const regEst = Math.max(bike.priceArs * 0.065, 150000) + 95000;
        const onRoadEst = bike.priceArs + regEst;
        const accent =
          CATEGORY_ACCENT[bike.category] ??
          "from-slate-700/30 to-slate-900 border-slate-700 text-slate-300";

        return (
          <div
            key={bike.id}
            className="flex flex-col justify-between overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/90 transition hover:border-emerald-500/50"
          >
            {/* Visual Banner */}
            <div className={`bg-gradient-to-br p-3.5 ${accent}`}>
              <div className="flex items-center justify-between">
                <span className="rounded-full bg-slate-950/60 px-2.5 py-0.5 text-[10px] font-bold tracking-wider uppercase">
                  {bike.category}
                </span>
                <span className="rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] font-semibold text-emerald-200">
                  {bike.stock} en stock
                </span>
              </div>
              <div className="mt-3 flex items-center gap-2.5">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-950/60">
                  <Bike className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-xs font-medium text-slate-300">{bike.brand}</p>
                  <h4 className="text-sm font-bold text-white">
                    {bike.model} ({bike.year})
                  </h4>
                </div>
              </div>
            </div>

            {/* Datos y Botones Interactivos */}
            <div className="space-y-2.5 p-3.5">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span className="inline-flex items-center gap-1">
                  <Gauge className="h-3.5 w-3.5" />
                  {bike.displacementCc} cc
                </span>
                <span>Lista: {formatArs(bike.priceArs)}</span>
              </div>

              <div className="rounded-xl bg-slate-950/80 p-2.5">
                <p className="text-[10px] uppercase tracking-wider text-slate-500">
                  Estimado puesta en calle
                </p>
                <p className="text-base font-bold text-emerald-400">
                  {formatArs(onRoadEst)}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-1.5 pt-1">
                <button
                  type="button"
                  onClick={() =>
                    onQuickAction(
                      `Quiero cotizar la ${bike.brand} ${bike.model} en 12 cuotas con patentamiento.`
                    )
                  }
                  className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2 py-1.5 text-[11px] font-semibold text-slate-200 transition hover:border-emerald-500/50 hover:text-emerald-300"
                >
                  <Calculator className="h-3 w-3" />
                  12 cuotas
                </button>
                <button
                  type="button"
                  onClick={() =>
                    onQuickAction(
                      `Quiero cotizar la ${bike.brand} ${bike.model} en 18 cuotas financiando patentamiento.`
                    )
                  }
                  className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2 py-1.5 text-[11px] font-semibold text-slate-200 transition hover:border-emerald-500/50 hover:text-emerald-300"
                >
                  <Calculator className="h-3 w-3" />
                  18 cuotas
                </button>
              </div>

              <button
                type="button"
                onClick={() =>
                  onQuickAction(
                    `Me interesa reservar la ${bike.brand} ${bike.model}. ¿Qué necesitás para avanzar?`
                  )
                }
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-emerald-600 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-500"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Quiero esta moto
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
