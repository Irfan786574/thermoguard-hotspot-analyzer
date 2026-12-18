import ProbabilityBar from "./ProbabilityBar";
import SeverityBadge from "./SeverityBadge";

export default function HotspotDetail({ hotspot }) {
  if (!hotspot) {
    return (
      <div className="flex h-full min-h-64 items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center dark:border-slate-700 dark:bg-slate-900">
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Select a hotspot box or table row to inspect its ResNet18 input crop and tabular features.
        </p>
      </div>
    );
  }

  const metrics = [
    ["Peak Temp", `${hotspot.tmax.toFixed(2)} °C`],
    ["Mean Temp", `${hotspot.tmean.toFixed(2)} °C`],
    ["Ring Mean", `${hotspot.ring.toFixed(2)} °C`],
    ["Local ΔT", `+${hotspot.dt.toFixed(2)} °C`],
    ["SNR", `${hotspot.snr.toFixed(2)} dB`],
    ["Area", `${hotspot.area} px`],
    ["Fill Ratio", hotspot.fill.toFixed(3)],
    ["Aspect Ratio", hotspot.aspect.toFixed(3)],
    ["Box (x,y,w,h)", `${hotspot.x}, ${hotspot.y}, ${hotspot.w}, ${hotspot.h}`],
    ["Rel Center", `(${hotspot.cx_rel}, ${hotspot.cy_rel})`],
  ];

  return (
    <div className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white">
            Hotspot #{hotspot.id}
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Dual-model inspection & feature breakdown
          </p>
        </div>
        <SeverityBadge level={hotspot.severity} />
      </div>

      {/* ResNet18 Crop */}
      <div className="flex items-center gap-4 rounded-xl bg-slate-50 p-3 dark:bg-slate-800/60">
        {hotspot.crop_png && (
          <img
            src={hotspot.crop_png}
            alt={`Hotspot ${hotspot.id} crop`}
            className="h-24 w-24 shrink-0 rounded-lg border border-slate-200 object-cover [image-rendering:pixelated] dark:border-slate-700"
          />
        )}
        <div className="flex-1 space-y-3">
          <ProbabilityBar label="Random Forest" value={hotspot.rf_prob} />
          <ProbabilityBar label="ResNet18 (CNN)" value={hotspot.cnn_prob} />
        </div>
      </div>

      {/* Feature Grid */}
      <div className="grid grid-cols-2 gap-2.5">
        {metrics.map(([label, val]) => (
          <div
            key={label}
            className="rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-800/40"
          >
            <p className="text-[0.6875rem] text-slate-500 dark:text-slate-400">{label}</p>
            <p className="mt-0.5 text-xs font-semibold tabular-nums text-slate-800 dark:text-slate-100">
              {val}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
