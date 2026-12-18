import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, ChevronDown, ChevronUp, Loader2, Sparkles } from "lucide-react";
import toast from "react-hot-toast";
import api from "../api/client";
import Dropzone from "../components/Dropzone";

const PALETTES = [
  { id: "auto", label: "Auto-detect palette" },
  { id: "iron", label: "FLIR Iron" },
  { id: "inferno", label: "Inferno" },
  { id: "magma", label: "Magma" },
  { id: "plasma", label: "Plasma" },
  { id: "jet", label: "Jet" },
  { id: "rainbow", label: "Rainbow" },
  { id: "hot", label: "Hot" },
  { id: "gray", label: "White-Hot (Grayscale)" },
];

const PIPELINE_STEPS = [
  "Uploading thermal capture",
  "Extracting radiometric / colour temperature matrix",
  "Detecting hotspots & computing 13 thermal features",
  "Running Random Forest classifier",
  "Running ResNet18 transfer-learning model",
];

export default function Analyze() {
  const navigate = useNavigate();
  const [thermalFile, setThermalFile] = useState(null);
  const [thermalPreview, setThermalPreview] = useState(null);
  const [opticalFile, setOpticalFile] = useState(null);
  const [opticalPreview, setOpticalPreview] = useState(null);

  const [showAdvanced, setShowAdvanced] = useState(false);
  const [palette, setPalette] = useState("auto");
  const [tmin, setTmin] = useState("");
  const [tmax, setTmax] = useState("");

  const [analyzing, setAnalyzing] = useState(false);
  const [activeStep, setActiveStep] = useState(0);

  useEffect(() => {
    return () => {
      if (thermalPreview) URL.revokeObjectURL(thermalPreview);
      if (opticalPreview) URL.revokeObjectURL(opticalPreview);
    };
  }, [thermalPreview, opticalPreview]);

  useEffect(() => {
    if (!analyzing) return;
    setActiveStep(0);
    const id = setInterval(() => {
      setActiveStep((s) => (s < PIPELINE_STEPS.length - 1 ? s + 1 : s));
    }, 650);
    return () => clearInterval(id);
  }, [analyzing]);

  const selectThermal = (file) => {
    if (thermalPreview) URL.revokeObjectURL(thermalPreview);
    setThermalFile(file);
    setThermalPreview(URL.createObjectURL(file));
  };

  const selectOptical = (file) => {
    if (opticalPreview) URL.revokeObjectURL(opticalPreview);
    setOpticalFile(file);
    setOpticalPreview(URL.createObjectURL(file));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!thermalFile) {
      toast.error("Please select a thermal image first.");
      return;
    }

    const form = new FormData();
    form.append("thermal", thermalFile);
    if (opticalFile) form.append("optical", opticalFile);
    if (palette) form.append("palette", palette);
    if (tmin !== "") form.append("tmin", tmin);
    if (tmax !== "") form.append("tmax", tmax);

    setAnalyzing(true);
    try {
      const { data } = await api.post("/analyses", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success("Analysis complete!");
      navigate(`/analysis/${data.id}`);
    } catch (err) {
      toast.error(err?.response?.data?.message || "Failed to analyze image.");
      setAnalyzing(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Analyze Thermal Capture
        </h1>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Upload a radiometric FLIR JPG (exact °C) or any thermal PNG/JPG/BMP/TIFF image from your computer.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="grid gap-6 md:grid-cols-2">
          <Dropzone
            label="Thermal Image"
            hint="FLIR radiometric JPG, or PNG/JPG thermal export (max 20 MB)"
            file={thermalFile}
            previewUrl={thermalPreview}
            onSelect={selectThermal}
            onClear={() => {
              if (thermalPreview) URL.revokeObjectURL(thermalPreview);
              setThermalFile(null);
              setThermalPreview(null);
            }}
            required
          />

          <Dropzone
            label="Optical Reference Image (Optional)"
            hint="Standard visible-light photo of the equipment for side-by-side comparison"
            file={opticalFile}
            previewUrl={opticalPreview}
            onSelect={selectOptical}
            onClear={() => {
              if (opticalPreview) URL.revokeObjectURL(opticalPreview);
              setOpticalFile(null);
              setOpticalPreview(null);
            }}
          />
        </div>

        {/* Advanced Fallback Settings */}
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setShowAdvanced((s) => !s)}
            className="flex w-full items-center justify-between px-5 py-3.5 text-left text-sm font-semibold text-slate-800 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-800/60"
          >
            <span>Advanced Calibration (Non-radiometric PNG / JPG fallback)</span>
            {showAdvanced ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          </button>

          {showAdvanced && (
            <div className="space-y-4 border-t border-slate-200 px-5 py-4 dark:border-slate-800">
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Only used when the image has no radiometric FLIR data — read Tmin and Tmax from the
                image&apos;s colour scale bar. Defaults to 15–45 °C if left blank.
              </p>
              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Colour Palette
                  </label>
                  <select
                    value={palette}
                    onChange={(e) => setPalette(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-orange-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    {PALETTES.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Tmin (°C)
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    placeholder="15"
                    value={tmin}
                    onChange={(e) => setTmin(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-orange-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Tmax (°C)
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    placeholder="45"
                    value={tmax}
                    onChange={(e) => setTmax(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-orange-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                </div>
              </div>
            </div>
          )}
        </div>

        <AnimatePresence>
          {analyzing && (
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="rounded-2xl border border-orange-200 bg-orange-50/70 p-5 dark:border-orange-900/60 dark:bg-orange-950/30"
            >
              <p className="mb-3 text-xs font-bold uppercase tracking-wider text-orange-700 dark:text-orange-300">
                Running Dual-Model Inference Pipeline
              </p>
              <div className="space-y-2">
                {PIPELINE_STEPS.map((label, idx) => {
                  const done = idx < activeStep;
                  const current = idx === activeStep;
                  return (
                    <div key={label} className="flex items-center gap-2.5 text-xs">
                      {done ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                      ) : current ? (
                        <Loader2 className="h-4 w-4 animate-spin text-orange-600 dark:text-orange-400" />
                      ) : (
                        <span className="h-4 w-4 rounded-full border border-slate-300 dark:border-slate-700" />
                      )}
                      <span
                        className={
                          done || current
                            ? "font-semibold text-slate-900 dark:text-white"
                            : "text-slate-400 dark:text-slate-500"
                        }
                      >
                        {label}
                      </span>
                    </div>
                  );
                })}
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={!thermalFile || analyzing}
            className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-orange-500 to-red-600 px-6 py-3 text-sm font-semibold text-white shadow-md shadow-orange-500/25 transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {analyzing ? "Analyzing..." : "Run Random Forest + ResNet18"}
          </button>
        </div>
      </form>
    </div>
  );
}
