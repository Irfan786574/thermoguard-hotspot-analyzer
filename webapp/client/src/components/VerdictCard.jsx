import { AlertTriangle, CheckCircle2 } from "lucide-react";

export default function VerdictCard({ title, subtitle, status, maxProb, nFault, totalHotspots, accent = "orange" }) {
  const isFault = status === "FAULT";
  const pct = Math.max(0, Math.min(100, (maxProb || 0) * 100));

  return (
    <div
      className={`relative overflow-hidden rounded-2xl border p-5 shadow-xs transition ${
        isFault
          ? "border-red-200 bg-gradient-to-br from-white via-white to-red-50/70 dark:border-red-900/60 dark:from-slate-900 dark:via-slate-900 dark:to-red-950/30"
          : "border-emerald-200 bg-gradient-to-br from-white via-white to-emerald-50/70 dark:border-emerald-900/60 dark:from-slate-900 dark:via-slate-900 dark:to-emerald-950/30"
      }`}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <span
            className={`inline-flex items-center gap-1.5 rounded-lg px-2 py-0.5 text-[0.6875rem] font-semibold uppercase tracking-wider ${
              accent === "indigo"
                ? "bg-indigo-100 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300"
                : "bg-orange-100 text-orange-700 dark:bg-orange-950/70 dark:text-orange-300"
            }`}
          >
            {title}
          </span>
          <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>
        </div>

        <div
          className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-sm font-bold ${
            isFault
              ? "bg-red-600 text-white shadow-sm shadow-red-600/20"
              : "bg-emerald-600 text-white shadow-sm shadow-emerald-600/20"
          }`}
        >
          {isFault ? <AlertTriangle className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
          <span>{status}</span>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-2 gap-4">
        <div>
          <p className="text-xs text-slate-500 dark:text-slate-400">Peak P(fault)</p>
          <p className="mt-0.5 text-2xl font-bold tabular-nums text-slate-900 dark:text-white">
            {pct.toFixed(1)}%
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-500 dark:text-slate-400">Flagged Hotspots</p>
          <p className="mt-0.5 text-2xl font-bold tabular-nums text-slate-900 dark:text-white">
            {nFault}
            <span className="text-sm font-normal text-slate-400"> / {totalHotspots}</span>
          </p>
        </div>
      </div>

      <div className="mt-4">
        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              isFault
                ? "bg-gradient-to-r from-orange-500 to-red-600"
                : "bg-gradient-to-r from-emerald-500 to-teal-500"
            }`}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>
    </div>
  );
}
