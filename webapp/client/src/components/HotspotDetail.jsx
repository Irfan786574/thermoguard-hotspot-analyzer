import ProbabilityBar from "./ProbabilityBar";
import SeverityBadge from "./SeverityBadge";

export default function HotspotDetail({ hotspot, threshold = 0.5 }) {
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

  const vf = hotspot.visible_features;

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
          <ProbabilityBar label="Random Forest" value={hotspot.rf_prob} threshold={threshold} />
          <ProbabilityBar label="ResNet18 (CNN)" value={hotspot.cnn_prob} threshold={threshold} />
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

      {/* Visible-Light & Reflection Check */}
      {vf && vf.v_ok === 1 && (
        <div className="space-y-2.5 border-t border-slate-200 pt-4 dark:border-slate-800">
          <div className="flex items-center justify-between gap-2">
            <h4 className="text-xs font-bold text-slate-800 dark:text-slate-100">
              Visible-Light & Reflection Check
            </h4>
            <span
              className={`rounded-full px-2 py-0.5 text-[0.6875rem] font-semibold ${
                vf.reflection_risk
                  ? "bg-amber-100 text-amber-700 dark:bg-amber-950/70 dark:text-amber-300"
                  : "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300"
              }`}
            >
              {vf.reflection_risk ? "Possible Glint / Reflection" : "Low Glint"}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {[
              ["Brightness", `${(vf.v_bright * 100).toFixed(0)}%`],
              ["Specular Glint", `${(vf.v_spec * 100).toFixed(1)}%`],
              ["Context Glint", `${(vf.v_spec_ctx * 100).toFixed(1)}%`],
              ["Texture", `${vf.v_tex}`],
              ["Edge Density", `${(vf.v_edge * 100).toFixed(1)}%`],
              ["Saturation", `${(vf.v_sat * 100).toFixed(0)}%`],
            ].map(([label, val]) => (
              <div
                key={label}
                className="rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-1.5 dark:border-slate-800 dark:bg-slate-800/40"
              >
                <p className="text-[0.6875rem] text-slate-500 dark:text-slate-400">{label}</p>
                <p className="text-xs font-semibold tabular-nums text-slate-800 dark:text-slate-100">
                  {val}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
