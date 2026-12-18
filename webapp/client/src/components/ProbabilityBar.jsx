export default function ProbabilityBar({ label, value = 0, threshold = 0.5 }) {
  const pct = Math.max(0, Math.min(100, value * 100));
  const isFault = value >= threshold;
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-slate-600 dark:text-slate-300">{label}</span>
        <span
          className={`font-semibold tabular-nums ${
            isFault ? "text-red-600 dark:text-red-400" : "text-emerald-600 dark:text-emerald-400"
          }`}
        >
          {pct.toFixed(1)}% ({isFault ? "FAULT" : "HARMLESS"})
        </span>
      </div>
      <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        <div
          className={`h-full rounded-full transition-all duration-500 ${
            isFault
              ? "bg-gradient-to-r from-orange-500 to-red-600"
              : "bg-gradient-to-r from-emerald-500 to-teal-500"
          }`}
          style={{ width: `${pct}%` }}
        />
        <div
          className="absolute top-0 bottom-0 w-0.5 bg-slate-900/40 dark:bg-white/50"
          style={{ left: `${threshold * 100}%` }}
          title={`Decision threshold (${threshold * 100}%)`}
        />
      </div>
    </div>
  );
}
