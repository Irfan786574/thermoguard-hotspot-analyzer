import { useMemo, useState } from "react";
import { ArrowDownUp } from "lucide-react";
import SeverityBadge from "./SeverityBadge";

export default function HotspotTable({
  hotspots = [],
  selectedId,
  hoveredId,
  onSelectId,
  onHoverId,
  threshold = 0.5,
}) {
  const [sortBy, setSortBy] = useState("max_prob"); // max_prob | dt | rf_prob | cnn_prob
  const [desc, setDesc] = useState(true);

  const sorted = useMemo(() => {
    const copy = [...hotspots];
    copy.sort((a, b) => {
      const valA =
        sortBy === "max_prob" ? Math.max(a.rf_prob, a.cnn_prob) : Number(a[sortBy] || 0);
      const valB =
        sortBy === "max_prob" ? Math.max(b.rf_prob, b.cnn_prob) : Number(b[sortBy] || 0);
      return desc ? valB - valA : valA - valB;
    });
    return copy;
  }, [hotspots, sortBy, desc]);

  const toggleSort = (col) => {
    if (sortBy === col) {
      setDesc((d) => !d);
    } else {
      setSortBy(col);
      setDesc(true);
    }
  };

  if (!hotspots.length) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-xs dark:border-slate-800 dark:bg-slate-900">
        <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">
          No candidate hotspots exceeded the local contrast threshold
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Both Random Forest and ResNet18 classify this thermal scene as OK.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
        <div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
            Detected Hotspots ({hotspots.length})
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Click a row or bounding box to inspect features and the ResNet18 crop
          </p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-[0.6875rem] font-semibold uppercase tracking-wider text-slate-500 dark:bg-slate-800/60 dark:text-slate-400">
            <tr>
              <th className="px-4 py-2.5">ID</th>
              <th className="px-4 py-2.5">Tmax</th>
              <th className="px-4 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("dt")}
                  className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                >
                  ΔT <ArrowDownUp className="h-3 w-3" />
                </button>
              </th>
              <th className="px-4 py-2.5">SNR</th>
              <th className="px-4 py-2.5">Severity</th>
              <th className="px-4 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("rf_prob")}
                  className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                >
                  Random Forest <ArrowDownUp className="h-3 w-3" />
                </button>
              </th>
              <th className="px-4 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("cnn_prob")}
                  className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                >
                  ResNet18 <ArrowDownUp className="h-3 w-3" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {sorted.map((h) => {
              const isSelected = selectedId === h.id;
              const isHovered = hoveredId === h.id;
              return (
                <tr
                  key={h.id}
                  onClick={() => onSelectId(h.id)}
                  onMouseEnter={() => onHoverId(h.id)}
                  onMouseLeave={() => onHoverId(null)}
                  className={`cursor-pointer transition ${
                    isSelected
                      ? "bg-orange-50/90 dark:bg-orange-950/40"
                      : isHovered
                      ? "bg-slate-50 dark:bg-slate-800/60"
                      : "hover:bg-slate-50 dark:hover:bg-slate-800/40"
                  }`}
                >
                  <td className="px-4 py-3 font-bold text-slate-900 dark:text-white">#{h.id}</td>
                  <td className="px-4 py-3 font-medium tabular-nums text-slate-700 dark:text-slate-200">
                    {h.tmax.toFixed(1)} °C
                  </td>
                  <td className="px-4 py-3 font-semibold tabular-nums text-orange-600 dark:text-orange-400">
                    +{h.dt.toFixed(1)} °C
                  </td>
                  <td className="px-4 py-3 tabular-nums text-slate-600 dark:text-slate-300">
                    {h.snr.toFixed(1)} dB
                  </td>
                  <td className="px-4 py-3">
                    <SeverityBadge level={h.severity} />
                  </td>
                  <td className="px-4 py-3 tabular-nums">
                    <span
                      className={`font-semibold ${
                        h.rf_prob >= threshold
                          ? "text-red-600 dark:text-red-400"
                          : "text-emerald-600 dark:text-emerald-400"
                      }`}
                    >
                      {(h.rf_prob * 100).toFixed(1)}%
                    </span>
                    <span className="ml-1.5 text-[0.6875rem] uppercase text-slate-400">
                      {h.rf_prob >= threshold ? "fault" : "harmless"}
                    </span>
                  </td>
                  <td className="px-4 py-3 tabular-nums">
                    <span
                      className={`font-semibold ${
                        h.cnn_prob >= threshold
                          ? "text-red-600 dark:text-red-400"
                          : "text-emerald-600 dark:text-emerald-400"
                      }`}
                    >
                      {(h.cnn_prob * 100).toFixed(1)}%
                    </span>
                    <span className="ml-1.5 text-[0.6875rem] uppercase text-slate-400">
                      {h.cnn_prob >= threshold ? "fault" : "harmless"}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
