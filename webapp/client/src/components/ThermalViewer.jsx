import { useEffect, useRef, useState } from "react";
import { Eye, EyeOff, Layers, Maximize2, Tag, Thermometer } from "lucide-react";
import { COLORMAP_OPTIONS, renderTempsToCanvas } from "../utils/colormaps";

const BOX_COLORS = {
  OK: "#22c55e",
  MINOR: "#eab308",
  MODERATE: "#f97316",
  CRITICAL: "#ef4444",
};

export default function ThermalViewer({
  result,
  colormap,
  onColormapChange,
  selectedId,
  onSelectId,
  hoveredId,
  onHoverId,
}) {
  const temps = result?.temps;
  const hotspots = result?.hotspots || [];
  const images = result?.images || {};

  const canvasRef = useRef(null);
  const [tab, setTab] = useState("thermal"); // thermal | original | optical
  const [showBoxes, setShowBoxes] = useState(true);
  const [showLabels, setShowLabels] = useState(true);
  const [zoom, setZoom] = useState("fit"); // fit | 1x | 2x
  const [cursor, setCursor] = useState(null); // { x, y, temp, pctX, pctY }

  useEffect(() => {
    if (tab === "thermal" && canvasRef.current && temps?.grid?.length) {
      renderTempsToCanvas(canvasRef.current, temps, colormap);
    }
  }, [tab, temps, colormap]);

  const handleMouseMove = (e) => {
    if (!temps?.grid?.length) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = (e.clientX - rect.left) / rect.width;
    const relY = (e.clientY - rect.top) / rect.height;
    const px = Math.max(0, Math.min(temps.width - 1, Math.floor(relX * temps.width)));
    const py = Math.max(0, Math.min(temps.height - 1, Math.floor(relY * temps.height)));
    const tempVal = temps.grid[py]?.[px];
    setCursor({
      x: px,
      y: py,
      temp: tempVal,
      pctX: Math.max(0, Math.min(100, relX * 100)),
      pctY: Math.max(0, Math.min(100, relY * 100)),
    });
  };

  const baseRem = ((temps?.width || 160) * 3) / 16;
  const zoomWidthRem = zoom === "1x" ? baseRem : zoom === "2x" ? baseRem * 1.65 : null;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-3 dark:border-slate-800">
        <div className="flex items-center gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
          <button
            type="button"
            onClick={() => setTab("thermal")}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              tab === "thermal"
                ? "bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-white"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
            }`}
          >
            Thermal Map
          </button>
          <button
            type="button"
            onClick={() => setTab("original")}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              tab === "original"
                ? "bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-white"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
            }`}
          >
            Original Upload
          </button>
          {images.optical_png && (
            <button
              type="button"
              onClick={() => setTab("optical")}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                tab === "optical"
                  ? "bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-white"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
              }`}
            >
              Optical Photo
            </button>
          )}
          {images.overlay_png && (
            <button
              type="button"
              onClick={() => setTab("overlay")}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                tab === "overlay"
                  ? "bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-white"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
              }`}
            >
              50/50 Overlay
            </button>
          )}
        </div>

        {(tab === "thermal" || tab === "overlay" || (tab === "optical" && images.optical_aligned)) && (
          <div className="flex flex-wrap items-center gap-2">
            {tab === "thermal" && (
              <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 px-2.5 py-1 text-xs dark:border-slate-700">
                <Layers className="h-3.5 w-3.5 text-slate-400" />
                <select
                  value={colormap}
                  onChange={(e) => onColormapChange(e.target.value)}
                  aria-label="Colormap"
                  className="bg-transparent font-medium text-slate-700 outline-none dark:text-slate-200"
                >
                  {COLORMAP_OPTIONS.map((opt) => (
                    <option key={opt.id} value={opt.id} className="dark:bg-slate-900">
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <button
              type="button"
              onClick={() => setShowBoxes((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-medium transition ${
                showBoxes
                  ? "border-orange-300 bg-orange-50 text-orange-700 dark:border-orange-800 dark:bg-orange-950/60 dark:text-orange-300"
                  : "border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-400"
              }`}
            >
              {showBoxes ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
              Boxes
            </button>

            <button
              type="button"
              onClick={() => setShowLabels((v) => !v)}
              disabled={!showBoxes}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-medium transition disabled:opacity-40 ${
                showLabels && showBoxes
                  ? "border-orange-300 bg-orange-50 text-orange-700 dark:border-orange-800 dark:bg-orange-950/60 dark:text-orange-300"
                  : "border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-400"
              }`}
            >
              <Tag className="h-3.5 w-3.5" />
              Labels
            </button>

            <div className="flex items-center gap-1 rounded-xl border border-slate-200 p-0.5 text-xs dark:border-slate-700">
              <Maximize2 className="ml-1.5 h-3 w-3 text-slate-400" />
              {["fit", "1x", "2x"].map((z) => (
                <button
                  key={z}
                  type="button"
                  onClick={() => setZoom(z)}
                  className={`rounded-lg px-2 py-1 font-medium uppercase ${
                    zoom === z
                      ? "bg-slate-900 text-white dark:bg-white dark:text-slate-900"
                      : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                  }`}
                >
                  {z}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Viewer Canvas */}
      <div className="overflow-auto bg-slate-950/95 p-4">
        {(tab === "thermal" || tab === "overlay" || (tab === "optical" && images.optical_aligned)) && temps ? (
          <div className="flex justify-center">
            <div
              className={`relative select-none overflow-hidden rounded-xl shadow-lg ${
                zoom === "fit" ? "w-full max-w-2xl" : "shrink-0"
              }`}
              style={zoomWidthRem ? { width: `${zoomWidthRem}rem` } : undefined}
              onMouseMove={handleMouseMove}
              onMouseLeave={() => {
                setCursor(null);
                onHoverId(null);
              }}
            >
              {tab === "thermal" ? (
                <canvas
                  ref={canvasRef}
                  className="block h-auto w-full rounded-xl [image-rendering:pixelated]"
                />
              ) : (
                <img
                  src={tab === "overlay" ? images.overlay_png : images.optical_png}
                  alt={tab === "overlay" ? "50/50 thermal-optical overlay" : "Aligned optical photo"}
                  className="block h-auto w-full rounded-xl object-cover"
                />
              )}

              {showBoxes && (
                <svg
                  viewBox={`0 0 ${temps.width} ${temps.height}`}
                  className="pointer-events-auto absolute inset-0 h-full w-full"
                >
                  {hotspots.map((h) => {
                    const color = BOX_COLORS[h.severity] || "#f97316";
                    const active = selectedId === h.id || hoveredId === h.id;
                    const labelY = h.y > 10 ? h.y - 2 : h.y + h.h + 7;
                    return (
                      <g
                        key={h.id}
                        className="cursor-pointer"
                        onMouseEnter={() => onHoverId(h.id)}
                        onMouseLeave={() => onHoverId(null)}
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectId(h.id);
                        }}
                      >
                        {active && (
                          <rect
                            x={h.x - 1}
                            y={h.y - 1}
                            width={h.w + 2}
                            height={h.h + 2}
                            fill="rgba(255,255,255,0.12)"
                            stroke="#ffffff"
                            strokeWidth={0.9}
                            rx={0.8}
                          />
                        )}
                        <rect
                          x={h.x}
                          y={h.y}
                          width={h.w}
                          height={h.h}
                          fill={active ? "rgba(249,115,22,0.18)" : "transparent"}
                          stroke={color}
                          strokeWidth={active ? 1.5 : 1.0}
                          rx={0.5}
                        />
                        {showLabels && (
                          <g>
                            <text
                              x={h.x}
                              y={labelY}
                              fontSize="6.5"
                              fontWeight="700"
                              fill="#000000"
                              stroke="#000000"
                              strokeWidth="1.4"
                              paintOrder="stroke"
                            >
                              #{h.id} {h.tmax.toFixed(1)}°C
                            </text>
                            <text
                              x={h.x}
                              y={labelY}
                              fontSize="6.5"
                              fontWeight="700"
                              fill={color}
                            >
                              #{h.id} {h.tmax.toFixed(1)}°C
                            </text>
                          </g>
                        )}
                      </g>
                    );
                  })}
                </svg>
              )}

              {/* Crosshair + Temperature Tooltip */}
              {cursor && (
                <>
                  <div
                    className="pointer-events-none absolute top-0 bottom-0 w-px bg-white/30"
                    style={{ left: `${cursor.pctX}%` }}
                  />
                  <div
                    className="pointer-events-none absolute right-0 left-0 h-px bg-white/30"
                    style={{ top: `${cursor.pctY}%` }}
                  />
                  <div
                    className="pointer-events-none absolute z-10 -translate-y-full rounded-lg border border-slate-700 bg-slate-900/95 px-2.5 py-1 text-[0.6875rem] font-medium text-white shadow-lg backdrop-blur-xs"
                    style={{
                      left: `${Math.min(82, Math.max(4, cursor.pctX))}%`,
                      top: `${Math.max(14, cursor.pctY - 2)}%`,
                    }}
                  >
                    <span className="inline-flex items-center gap-1 tabular-nums">
                      <Thermometer className="h-3 w-3 text-orange-400" />
                      {cursor.temp !== undefined ? `${cursor.temp.toFixed(1)} °C` : "—"}
                    </span>
                    <span className="ml-2 text-slate-400 tabular-nums">
                      ({cursor.x}, {cursor.y})
                    </span>
                  </div>
                </>
              )}
            </div>
          </div>
        ) : (
          <div className="flex justify-center">
            <img
              src={tab === "optical" ? images.optical_png : images.original_preview}
              alt={tab === "optical" ? "Optical reference" : "Uploaded original"}
              className="max-h-[30rem] rounded-xl object-contain shadow-lg"
            />
          </div>
        )}
      </div>

      {/* Footer stats */}
      {temps && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 px-4 py-2.5 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <span>
            Grid: <strong className="text-slate-700 dark:text-slate-200">{temps.width} × {temps.height}</strong> px
            {" · "}
            Scene Ref: <strong className="text-slate-700 dark:text-slate-200">{temps.ref} °C</strong>
          </span>
          <span className="tabular-nums">
            Range: <strong className="text-slate-700 dark:text-slate-200">{temps.img_min} °C</strong> to{" "}
            <strong className="text-orange-600 dark:text-orange-400">{temps.img_max} °C</strong>
          </span>
        </div>
      )}
    </div>
  );
}
