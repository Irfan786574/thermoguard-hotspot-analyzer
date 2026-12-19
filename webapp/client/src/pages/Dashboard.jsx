import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Award,
  CheckCircle2,
  Cpu,
  Flame,
  Plus,
  Trash2,
  Trees,
} from "lucide-react";
import toast from "react-hot-toast";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api from "../api/client";
import MetricCard from "../components/MetricCard";
import SeverityBadge from "../components/SeverityBadge";
import Spinner from "../components/Spinner";

const SEVERITY_COLORS = {
  NONE: "#94a3b8",
  OK: "#22c55e",
  MINOR: "#eab308",
  MODERATE: "#f97316",
  CRITICAL: "#ef4444",
};

function ConfusionMatrixGrid({ title, data }) {
  if (!data) return null;
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-800/40">
      <p className="mb-2.5 text-xs font-bold text-slate-800 dark:text-slate-100">{title}</p>
      <div className="grid grid-cols-3 gap-1.5 text-center text-[0.6875rem]">
        <div />
        <div className="font-semibold text-slate-500 dark:text-slate-400">Pred OK</div>
        <div className="font-semibold text-slate-500 dark:text-slate-400">Pred Fault</div>

        <div className="flex items-center justify-end pr-1 font-semibold text-slate-500 dark:text-slate-400">
          True OK
        </div>
        <div className="rounded-lg bg-emerald-100 py-2 font-bold tabular-nums text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300">
          {data.tn}
        </div>
        <div className="rounded-lg bg-amber-100 py-2 font-bold tabular-nums text-amber-800 dark:bg-amber-950/70 dark:text-amber-300">
          {data.fp}
        </div>

        <div className="flex items-center justify-end pr-1 font-semibold text-slate-500 dark:text-slate-400">
          True Fault
        </div>
        <div className="rounded-lg bg-rose-100 py-2 font-bold tabular-nums text-rose-800 dark:bg-rose-950/70 dark:text-rose-300">
          {data.fn}
        </div>
        <div className="rounded-lg bg-emerald-100 py-2 font-bold tabular-nums text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300">
          {data.tp}
        </div>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [metrics, setMetrics] = useState(null);
  const [analyses, setAnalyses] = useState([]);
  const [stats, setStats] = useState(null);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sweepModel, setSweepModel] = useState("ResNet18");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [mRes, aRes, sRes, hRes] = await Promise.allSettled([
        api.get("/metrics"),
        api.get("/analyses?limit=8"),
        api.get("/users/me/stats"),
        api.get("/health"),
      ]);
      if (mRes.status === "fulfilled") setMetrics(mRes.value.data);
      if (aRes.status === "fulfilled") setAnalyses(aRes.value.data.analyses || []);
      if (sRes.status === "fulfilled") setStats(sRes.value.data);
      if (hRes.status === "fulfilled") setHealth(hRes.value.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleDelete = async (id) => {
    try {
      await api.delete(`/analyses/${id}`);
      setAnalyses((prev) => prev.filter((item) => item.id !== id));
      setStats((s) => (s ? { ...s, total_analyses: Math.max(0, s.total_analyses - 1) } : s));
      toast.success("Analysis removed.");
    } catch {
      toast.error("Failed to delete analysis.");
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Spinner label="Loading metrics and recent analyses..." />
      </div>
    );
  }

  const comp = metrics?.comparison || [];
  const rfRow = comp.find((r) => r.model.toLowerCase().includes("randomforest"));
  const cnnRow = comp.find((r) => r.model.toLowerCase().includes("resnet18"));
  const ruleRow = comp.find((r) => r.model.toLowerCase().includes("rule"));

  const groupedChartData = ["accuracy", "precision", "recall", "f1", "auc"].map((metric) => ({
    metric: metric.toUpperCase(),
    Rule: ruleRow ? Number((ruleRow[metric] * 100).toFixed(1)) : 0,
    RandomForest: rfRow ? Number((rfRow[metric] * 100).toFixed(1)) : 0,
    ResNet18: cnnRow ? Number((cnnRow[metric] * 100).toFixed(1)) : 0,
  }));

  // Combine ROC arrays onto common x grid for smooth multi-series chart
  const rocData = (() => {
    const rfPts = metrics?.roc?.random_forest || [];
    const cnnPts = metrics?.roc?.resnet18 || [];
    if (!rfPts.length && !cnnPts.length) return [];
    const interp = (pts, fpr) => {
      if (!pts.length) return 0;
      let prev = pts[0];
      for (const pt of pts) {
        if (pt.fpr >= fpr) {
          const span = pt.fpr - prev.fpr;
          if (span <= 0) return pt.tpr;
          const t = (fpr - prev.fpr) / span;
          return Number((prev.tpr + t * (pt.tpr - prev.tpr)).toFixed(3));
        }
        prev = pt;
      }
      return pts[pts.length - 1].tpr;
    };
    const steps = [];
    for (let i = 0; i <= 25; i++) {
      const fpr = Number((i / 25).toFixed(2));
      steps.push({
        fpr,
        RandomForest: interp(rfPts, fpr),
        ResNet18: interp(cnnPts, fpr),
        Baseline: fpr,
      });
    }
    return steps;
  })();

  // Combine Precision-Recall curves onto common recall grid (0.00..1.00)
  const prData = (() => {
    const rfPts = metrics?.pr?.random_forest || [];
    const cnnPts = metrics?.pr?.resnet18 || [];
    if (!rfPts.length && !cnnPts.length) return [];
    const interp = (pts, rec) => {
      if (!pts.length) return 0;
      let prev = pts[0];
      for (const pt of pts) {
        if (pt.recall >= rec) {
          const span = pt.recall - prev.recall;
          if (span <= 0) return pt.precision;
          const t = (rec - prev.recall) / span;
          return Number((prev.precision + t * (pt.precision - prev.precision)).toFixed(3));
        }
        prev = pt;
      }
      return pts[pts.length - 1].precision;
    };
    const steps = [];
    for (let i = 0; i <= 25; i++) {
      const recall = Number((i / 25).toFixed(2));
      steps.push({
        recall,
        RandomForest: interp(rfPts, recall),
        ResNet18: interp(cnnPts, recall),
      });
    }
    return steps;
  })();

  const sweepData = (metrics?.threshold_sweep || [])
    .filter((r) => r.model === sweepModel)
    .map((r) => ({
      threshold: r.threshold,
      Precision: Number(r.precision),
      Recall: Number(r.recall),
      F1: Number(r.f1),
    }));

  const mlUp = health?.ml && health.ml !== "down" && health.ml.models_loaded;

  return (
    <div className="space-y-6">
      {/* Header + Actions */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Diagnostics Dashboard
          </h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            5-fold GroupKFold validation across {metrics?.n_labelled_hotspots ?? "—"} labelled hotspots
            ({metrics?.n_labelled_faults ?? "—"} fault-like)
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div
            className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-medium ${
              mlUp
                ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900/60 dark:bg-emerald-950/50 dark:text-emerald-300"
                : "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-900/60 dark:bg-amber-950/50 dark:text-amber-300"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${mlUp ? "bg-emerald-500" : "bg-amber-500"}`}
            />
            {mlUp ? "API & ML Engine Ready" : "ML Engine Offline"}
          </div>

          <Link
            to="/analyze"
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-orange-500 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-sm shadow-orange-500/20 transition hover:opacity-95"
          >
            <Plus className="h-4 w-4" />
            New Analysis
          </Link>
        </div>
      </div>

      {/* Top KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-4">
        <MetricCard
          label="Random Forest AUC / F1"
          value={rfRow ? `${(rfRow.auc * 100).toFixed(1)}%` : "—"}
          hint={
            rfRow
              ? `Acc ${(rfRow.accuracy * 100).toFixed(1)}% · Prec ${(rfRow.precision * 100).toFixed(1)}% · Rec ${(rfRow.recall * 100).toFixed(1)}% · F1 ${(rfRow.f1 * 100).toFixed(1)}%`
              : "13 tabular features"
          }
          icon={Trees}
        />
        <MetricCard
          label="ResNet18 AUC / F1"
          value={cnnRow ? `${(cnnRow.auc * 100).toFixed(1)}%` : "—"}
          hint={
            cnnRow
              ? `Acc ${(cnnRow.accuracy * 100).toFixed(1)}% · Prec ${(cnnRow.precision * 100).toFixed(1)}% · Rec ${(cnnRow.recall * 100).toFixed(1)}% · F1 ${(cnnRow.f1 * 100).toFixed(1)}%`
              : "112px inferno crop CNN"
          }
          icon={Cpu}
        />
        <MetricCard
          label="Rule Baseline (ΔT ≥ 10°C)"
          value={ruleRow ? `${(ruleRow.f1 * 100).toFixed(1)}% F1` : "—"}
          hint={
            ruleRow
              ? `Acc ${(ruleRow.accuracy * 100).toFixed(1)}% · Prec ${(ruleRow.precision * 100).toFixed(1)}% · Rec ${(ruleRow.recall * 100).toFixed(1)}%`
              : "Threshold baseline"
          }
          icon={Award}
        />
        <MetricCard
          label="Your Uploaded Analyses"
          value={stats?.total_analyses ?? 0}
          hint={`${stats?.rf_faults ?? 0} RF faults · ${stats?.cnn_faults ?? 0} ResNet18 faults`}
          icon={Activity}
        />
      </div>

      {/* Charts Row: Model Comparison + ROC */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Model Performance Comparison (%)
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Out-of-fold validation metrics across Rule, Random Forest, and ResNet18
          </p>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={groupedChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} />
                <XAxis dataKey="metric" tick={{ fontSize: "0.7rem" }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: "0.7rem" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: "0.75rem",
                    border: "1px solid rgba(148,163,184,0.3)",
                    fontSize: "0.75rem",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "0.75rem" }} />
                <Bar dataKey="Rule" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="RandomForest" fill="#f97316" radius={[4, 4, 0, 0]} />
                <Bar dataKey="ResNet18" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            ROC Curves (Random Forest vs ResNet18)
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            True Positive Rate vs False Positive Rate on 5-fold OOF predictions
          </p>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={rocData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} />
                <XAxis dataKey="fpr" tick={{ fontSize: "0.7rem" }} label={{ value: "FPR", position: "insideBottom", offset: -2, fontSize: "0.7rem" }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: "0.7rem" }} label={{ value: "TPR", angle: -90, position: "insideLeft", fontSize: "0.7rem" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: "0.75rem",
                    border: "1px solid rgba(148,163,184,0.3)",
                    fontSize: "0.75rem",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "0.75rem" }} />
                <Line type="monotone" dataKey="RandomForest" stroke="#f97316" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="ResNet18" stroke="#6366f1" strokeWidth={2.5} dot={false} />
                <Line type="linear" dataKey="Baseline" stroke="#94a3b8" strokeDasharray="5 5" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* PR Curves + Decision Threshold Sweep */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Precision-Recall (PR) Curves
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Average Precision (AP) — RF: {metrics?.ap?.random_forest ?? "—"} · ResNet18:{" "}
            {metrics?.ap?.resnet18 ?? "—"} · Rule: {metrics?.ap?.rule ?? "—"}
          </p>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={prData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} />
                <XAxis dataKey="recall" tick={{ fontSize: "0.7rem" }} label={{ value: "Recall", position: "insideBottom", offset: -2, fontSize: "0.7rem" }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: "0.7rem" }} label={{ value: "Precision", angle: -90, position: "insideLeft", fontSize: "0.7rem" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: "0.75rem",
                    border: "1px solid rgba(148,163,184,0.3)",
                    fontSize: "0.75rem",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "0.75rem" }} />
                <Line type="monotone" dataKey="RandomForest" stroke="#f97316" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="ResNet18" stroke="#6366f1" strokeWidth={2.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                Decision Threshold Sweep (0.05 – 0.95)
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Precision, recall, and F1 tradeoff across decision cutoffs
              </p>
            </div>
            <div className="flex items-center gap-1 rounded-xl bg-slate-100 p-1 text-[0.6875rem] dark:bg-slate-800">
              {["RandomForest", "ResNet18"].map((name) => (
                <button
                  key={name}
                  type="button"
                  onClick={() => setSweepModel(name)}
                  className={`rounded-lg px-2.5 py-1 font-semibold transition ${
                    sweepModel === name
                      ? "bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-white"
                      : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white"
                  }`}
                >
                  {name === "RandomForest" ? "RF" : "ResNet18"}
                </button>
              ))}
            </div>
          </div>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={sweepData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} />
                <XAxis dataKey="threshold" tick={{ fontSize: "0.7rem" }} label={{ value: "Threshold", position: "insideBottom", offset: -2, fontSize: "0.7rem" }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: "0.7rem" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: "0.75rem",
                    border: "1px solid rgba(148,163,184,0.3)",
                    fontSize: "0.75rem",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "0.75rem" }} />
                <Line type="monotone" dataKey="Precision" stroke="#f97316" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="Recall" stroke="#6366f1" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="F1" stroke="#10b981" strokeWidth={2.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Confusion Matrices + Severity Distribution */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Confusion Matrices (OOF Validation)
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Threshold 0.50 for Random Forest & ResNet18; ΔT ≥ 10°C for Rule baseline
          </p>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <ConfusionMatrixGrid title="Rule (ΔT ≥ 10°C)" data={metrics?.confusion?.rule} />
            <ConfusionMatrixGrid title="Random Forest" data={metrics?.confusion?.random_forest} />
            <ConfusionMatrixGrid title="ResNet18" data={metrics?.confusion?.resnet18} />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Dataset Severity Breakdown
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Distribution across 895 substation captures
          </p>
          <div className="mt-3 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={metrics?.table4 || []}
                  dataKey="count"
                  nameKey="severity"
                  innerRadius="45%"
                  outerRadius="78%"
                  paddingAngle={2}
                >
                  {(metrics?.table4 || []).map((entry) => (
                    <Cell
                      key={entry.severity}
                      fill={SEVERITY_COLORS[entry.severity] || "#f97316"}
                    />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ borderRadius: "0.75rem", fontSize: "0.75rem" }} />
                <Legend wrapperStyle={{ fontSize: "0.7rem" }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Equipment Class Stats + Recent Analyses */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Equipment Class ΔT Statistics (°C)
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Hotspot local temperature excess across substation asset classes
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[0.6875rem] font-semibold uppercase text-slate-500 dark:bg-slate-800/60 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Class</th>
                  <th className="px-4 py-2.5">Hotspots</th>
                  <th className="px-4 py-2.5">Mean ΔT</th>
                  <th className="px-4 py-2.5">Median</th>
                  <th className="px-4 py-2.5">Max ΔT</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(metrics?.table2 || []).map((row) => (
                  <tr key={row.class}>
                    <td className="px-4 py-2.5 font-semibold text-slate-800 dark:text-slate-100">
                      {row.class}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums">{row.count}</td>
                    <td className="px-4 py-2.5 tabular-nums text-orange-600 dark:text-orange-400">
                      {Number(row.mean).toFixed(2)} °C
                    </td>
                    <td className="px-4 py-2.5 tabular-nums">{Number(row["50%"]).toFixed(2)} °C</td>
                    <td className="px-4 py-2.5 tabular-nums font-semibold">
                      {Number(row.max).toFixed(2)} °C
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                Recent Analyses
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Your latest uploaded images and dual-model verdicts
              </p>
            </div>
            <Link
              to="/analyze"
              className="text-xs font-semibold text-orange-600 hover:underline dark:text-orange-400"
            >
              + Analyze
            </Link>
          </div>

          {!analyses.length ? (
            <div className="flex flex-col items-center justify-center p-10 text-center">
              <Flame className="h-8 w-8 text-orange-500/70" />
              <p className="mt-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                No analyses yet
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Upload a FLIR or thermal image to see Random Forest and ResNet18 verdicts.
              </p>
              <Link
                to="/analyze"
                className="mt-4 rounded-xl bg-orange-500 px-4 py-2 text-xs font-semibold text-white hover:bg-orange-600"
              >
                Upload First Image
              </Link>
            </div>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {analyses.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between gap-3 px-5 py-3 transition hover:bg-slate-50 dark:hover:bg-slate-800/40"
                >
                  <Link to={`/analysis/${item.id}`} className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-slate-900 dark:text-white">
                      {item.filename}
                    </p>
                    <p className="mt-0.5 text-[0.6875rem] text-slate-500 dark:text-slate-400">
                      {item.n_hotspots} hotspot(s) · max ΔT {Number(item.max_dt || 0).toFixed(1)}°C ·{" "}
                      <span className="uppercase">{item.mode}</span>
                    </p>
                  </Link>

                  <div className="flex items-center gap-2">
                    <div className="flex flex-col items-end gap-1">
                      <div className="flex items-center gap-1.5 text-[0.6875rem]">
                        <span className="text-slate-400">RF</span>
                        <SeverityBadge level={item.rf_status} />
                        <span className="text-slate-400">CNN</span>
                        <SeverityBadge level={item.cnn_status} />
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDelete(item.id)}
                      aria-label="Delete analysis"
                      className="rounded-lg p-1.5 text-slate-400 transition hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/50 dark:hover:text-red-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
