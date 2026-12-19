import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Plus,
  Trash2,
} from "lucide-react";
import toast from "react-hot-toast";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import HotspotDetail from "../components/HotspotDetail";
import HotspotTable from "../components/HotspotTable";
import SeverityBadge from "../components/SeverityBadge";
import Spinner from "../components/Spinner";
import ThermalViewer from "../components/ThermalViewer";
import VerdictCard from "../components/VerdictCard";
import { downloadAnalysisCsv, downloadAnalysisPdf } from "../utils/report";

export default function AnalysisResult() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(true);
  const [colormap, setColormap] = useState("inferno");
  const [selectedId, setSelectedId] = useState(null);
  const [hoveredId, setHoveredId] = useState(null);
  const [threshold, setThreshold] = useState(0.5);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .get(`/analyses/${id}`)
      .then(({ data }) => {
        if (!active) return;
        setAnalysis(data);
        setSelectedId(data.result?.hotspots?.[0]?.id ?? null);
      })
      .catch((err) => {
        toast.error(err?.response?.data?.message || "Failed to load analysis.");
        navigate("/dashboard");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id, navigate]);

  const handleDelete = async () => {
    try {
      await api.delete(`/analyses/${id}`);
      toast.success("Analysis deleted.");
      navigate("/dashboard");
    } catch {
      toast.error("Could not delete analysis.");
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Spinner label="Loading analysis result..." />
      </div>
    );
  }

  if (!analysis) return null;

  const result = analysis.result;
  const v = result.verdicts;
  const hotspots = result.hotspots || [];
  const rfFaultsLive = hotspots.filter((h) => h.rf_prob >= threshold).length;
  const cnnFaultsLive = hotspots.filter((h) => h.cnn_prob >= threshold).length;
  const rfStatusLive = hotspots.length && v.random_forest.max_prob >= threshold ? "FAULT" : "OK";
  const cnnStatusLive = hotspots.length && v.resnet18.max_prob >= threshold ? "FAULT" : "OK";
  const agreeLive = rfStatusLive === cnnStatusLive;
  const selectedHotspot = hotspots.find((h) => h.id === selectedId) || null;
  const createdStr = new Date(
    analysis.created_at + (analysis.created_at.endsWith("Z") ? "" : "Z")
  ).toLocaleString();

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Dashboard
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              {analysis.filename}
            </h1>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[0.6875rem] font-semibold uppercase ${
                result.mode === "radiometric"
                  ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300"
                  : "bg-amber-100 text-amber-700 dark:bg-amber-950/70 dark:text-amber-300"
              }`}
            >
              {result.mode === "radiometric" ? `Radiometric (${result.reader})` : `Estimated (${result.palette})`}
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Analyzed {createdStr} · {result.timings_ms?.total ?? "—"} ms total inference
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => downloadAnalysisPdf(analysis, user, colormap)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5" /> PDF Report
          </button>
          <button
            type="button"
            onClick={() => downloadAnalysisCsv(analysis)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" /> CSV
          </button>
          <button
            type="button"
            onClick={handleDelete}
            className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-white px-3 py-2 text-xs font-semibold text-red-600 transition hover:bg-red-50 dark:border-red-900/60 dark:bg-slate-900 dark:text-red-400 dark:hover:bg-red-950/40"
          >
            <Trash2 className="h-3.5 w-3.5" /> Delete
          </button>
          <Link
            to="/analyze"
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-orange-500 to-red-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm shadow-orange-500/20"
          >
            <Plus className="h-3.5 w-3.5" /> New Analysis
          </Link>
        </div>
      </div>

      {/* Warnings */}
      {result.warnings?.length > 0 && (
        <div className="space-y-1.5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-200">
          {result.warnings.map((w, idx) => (
            <div key={idx} className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {/* Dual Model Verdicts */}
      <div className="grid gap-4 md:grid-cols-2">
        <VerdictCard
          title="Random Forest"
          subtitle="13 geometric & thermal hotspot features"
          status={rfStatusLive}
          maxProb={v.random_forest.max_prob}
          nFault={rfFaultsLive}
          totalHotspots={result.n_hotspots}
          accent="orange"
        />
        <VerdictCard
          title="ResNet18 (Transfer Learning)"
          subtitle="112px inferno crop convolutional classifier"
          status={cnnStatusLive}
          maxProb={v.resnet18.max_prob}
          nFault={cnnFaultsLive}
          totalHotspots={result.n_hotspots}
          accent="indigo"
        />
      </div>

      {/* Decision Threshold Slider */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white px-5 py-3 text-xs shadow-xs dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="threshold-slider" className="font-semibold text-slate-700 dark:text-slate-200">
            Decision Threshold:
          </label>
          <input
            id="threshold-slider"
            type="range"
            min="0.05"
            max="0.95"
            step="0.05"
            value={threshold}
            onChange={(e) => setThreshold(Number(e.target.value))}
            className="w-40 accent-orange-500"
          />
          <span className="rounded-lg bg-slate-100 px-2 py-0.5 font-bold tabular-nums text-slate-800 dark:bg-slate-800 dark:text-white">
            {threshold.toFixed(2)} ({(threshold * 100).toFixed(0)}%)
          </span>
          {threshold !== 0.5 && (
            <button
              type="button"
              onClick={() => setThreshold(0.5)}
              className="text-[0.6875rem] font-semibold text-orange-600 hover:underline dark:text-orange-400"
            >
              Reset (0.50)
            </button>
          )}
        </div>
        <span className="text-[0.6875rem] text-slate-500 dark:text-slate-400">
          Lower threshold catches more faults (higher recall); higher threshold reduces false alarms.
        </span>
      </div>

      {/* Rule Baseline & Agreement Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-5 py-3 text-xs shadow-xs dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-semibold text-slate-600 dark:text-slate-300">
            Rule Baseline (ΔT ≥ 10°C):
          </span>
          <SeverityBadge level={v.rule.status} />
          <span className="text-slate-500 dark:text-slate-400">
            Worst severity: <SeverityBadge level={v.rule.severity} /> · Max ΔT{" "}
            <strong className="text-slate-800 dark:text-slate-100">{v.rule.max_dt.toFixed(1)} °C</strong>
          </span>
        </div>

        <div className="inline-flex items-center gap-1.5 font-semibold">
          {agreeLive ? (
            <span className="inline-flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 className="h-4 w-4" /> Random Forest & ResNet18 Agree ({rfStatusLive})
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-amber-600 dark:text-amber-400">
              <AlertTriangle className="h-4 w-4" /> Models Disagree (RF: {rfStatusLive} vs ResNet18: {cnnStatusLive})
            </span>
          )}
        </div>
      </div>

      {/* Interactive Viewer + Selected Hotspot Detail */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <ThermalViewer
            result={result}
            colormap={colormap}
            onColormapChange={setColormap}
            selectedId={selectedId}
            onSelectId={setSelectedId}
            hoveredId={hoveredId}
            onHoverId={setHoveredId}
          />
        </div>
        <div className="lg:col-span-4">
          <HotspotDetail hotspot={selectedHotspot} threshold={threshold} />
        </div>
      </div>

      {/* Hotspot Table */}
      <HotspotTable
        hotspots={hotspots}
        selectedId={selectedId}
        hoveredId={hoveredId}
        onSelectId={setSelectedId}
        onHoverId={setHoveredId}
        threshold={threshold}
      />
    </div>
  );
}
