import { jsPDF } from "jspdf";
import { autoTable } from "jspdf-autotable";
import { renderTempsToCanvas } from "./colormaps";

const SEVERITY_HEX = {
  OK: "#78c878",
  MINOR: "#ffc83c",
  MODERATE: "#ff8c28",
  CRITICAL: "#ff3c3c",
};

function buildAnnotatedDataUrl(result, colormap = "inferno") {
  const temps = result?.temps;
  if (!temps?.grid?.length) return result?.images?.thermal_png || null;

  const baseCanvas = document.createElement("canvas");
  renderTempsToCanvas(baseCanvas, temps, colormap);

  const scale = 4;
  const out = document.createElement("canvas");
  out.width = temps.width * scale;
  out.height = temps.height * scale;
  const ctx = out.getContext("2d");
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(baseCanvas, 0, 0, out.width, out.height);

  ctx.lineWidth = 2;
  ctx.font = "bold 12px sans-serif";
  for (const h of result.hotspots || []) {
    const col = SEVERITY_HEX[h.severity] || "#f97316";
    const x = h.x * scale;
    const y = h.y * scale;
    const w = h.w * scale;
    const hh = h.h * scale;
    ctx.strokeStyle = col;
    ctx.strokeRect(x, y, w, hh);
    const label = `#${h.id} ${h.tmax.toFixed(1)}C`;
    const ly = y > 18 ? y - 5 : y + hh + 14;
    ctx.fillStyle = "rgba(0,0,0,0.75)";
    ctx.fillText(label, x + 1, ly + 1);
    ctx.fillStyle = col;
    ctx.fillText(label, x, ly);
  }
  return out.toDataURL("image/png");
}

export function downloadAnalysisPdf(analysis, user, colormap = "inferno") {
  const result = analysis.result;
  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const pageWidth = doc.internal.pageSize.getWidth();

  doc.setFontSize(18);
  doc.setTextColor(15, 23, 42);
  doc.text("ThermoGuard — Thermal Hotspot Analysis Report", 40, 44);

  doc.setFontSize(10);
  doc.setTextColor(71, 85, 105);
  doc.text(`Analyst: ${user?.name || "Unknown"} (${user?.email || ""})`, 40, 64);
  doc.text(`File: ${analysis.filename}   |   Mode: ${result.mode} (${result.reader})`, 40, 79);
  doc.text(`Analyzed: ${new Date(analysis.created_at + (analysis.created_at.endsWith("Z") ? "" : "Z")).toLocaleString()}`, 40, 94);

  let y = 112;
  if (result.warnings?.length) {
    doc.setFontSize(9);
    doc.setTextColor(180, 83, 9);
    for (const w of result.warnings) {
      const lines = doc.splitTextToSize(`Warning: ${w}`, pageWidth - 80);
      doc.text(lines, 40, y);
      y += lines.length * 12 + 4;
    }
  }

  const v = result.verdicts;
  autoTable(doc, {
    startY: y + 4,
    head: [["Model / Method", "Verdict", "Detail"]],
    body: [
      [
        "Random Forest (13 tabular features)",
        v.random_forest.status,
        `Max P(fault) = ${(v.random_forest.max_prob * 100).toFixed(1)}% (${v.random_forest.n_fault} fault hotspot(s))`,
      ],
      [
        "ResNet18 (112px thermal crop CNN)",
        v.resnet18.status,
        `Max P(fault) = ${(v.resnet18.max_prob * 100).toFixed(1)}% (${v.resnet18.n_fault} fault hotspot(s))`,
      ],
      [
        "Rule Baseline (dT >= 10 C)",
        v.rule.status,
        `Worst severity: ${v.rule.severity} | Max dT = ${v.rule.max_dt.toFixed(2)} C`,
      ],
    ],
    theme: "grid",
    headStyles: { fillColor: [234, 88, 12] },
    styles: { fontSize: 9 },
  });

  y = doc.lastAutoTable.finalY + 16;

  const imgUrl = buildAnnotatedDataUrl(result, colormap);
  if (imgUrl) {
    const aspect = result.temps ? result.temps.height / result.temps.width : 0.75;
    const imgW = Math.min(280, pageWidth - 80);
    const imgH = imgW * aspect;
    if (y + imgH > 740) {
      doc.addPage();
      y = 40;
    }
    doc.addImage(imgUrl, "PNG", 40, y, imgW, imgH);
    doc.setFontSize(9);
    doc.setTextColor(71, 85, 105);
    doc.text(
      `Scene ref: ${result.temps.ref} C | Range: ${result.temps.img_min} to ${result.temps.img_max} C | Hotspots: ${result.n_hotspots}`,
      40,
      y + imgH + 14
    );
    y += imgH + 28;
  }

  if (result.hotspots?.length) {
    autoTable(doc, {
      startY: y,
      head: [["#", "Tmax (C)", "dT (C)", "SNR (dB)", "Area (px)", "Severity", "P(RF)", "P(ResNet18)"]],
      body: result.hotspots.map((h) => [
        `#${h.id}`,
        h.tmax.toFixed(1),
        h.dt.toFixed(1),
        h.snr.toFixed(1),
        h.area,
        h.severity,
        `${(h.rf_prob * 100).toFixed(1)}% (${h.rf_label})`,
        `${(h.cnn_prob * 100).toFixed(1)}% (${h.cnn_label})`,
      ]),
      theme: "striped",
      headStyles: { fillColor: [30, 41, 59] },
      styles: { fontSize: 8.5 },
    });
    y = doc.lastAutoTable.finalY + 18;
  }

  doc.setFontSize(8);
  doc.setTextColor(100, 116, 139);
  doc.text(
    "Note: Model labels reflect visual expert judgement on substation thermal imagery rather than confirmed maintenance records.",
    40,
    Math.min(y, 805)
  );

  const safeName = (analysis.filename || "analysis").replace(/\.[^.]+$/, "");
  doc.save(`${safeName}_thermal_report.pdf`);
}

export function downloadAnalysisCsv(analysis) {
  const result = analysis.result;
  const v = result.verdicts;
  const headers = [
    "filename",
    "mode",
    "rf_verdict",
    "resnet18_verdict",
    "rule_verdict",
    "hotspot_id",
    "x",
    "y",
    "w",
    "h",
    "area",
    "fill",
    "aspect",
    "tmax_C",
    "tmean_C",
    "ring_C",
    "dt_C",
    "snr_dB",
    "severity",
    "rf_prob",
    "rf_label",
    "cnn_prob",
    "cnn_label",
  ];

  const escape = (val) => {
    const s = String(val ?? "");
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };

  const rows = result.hotspots?.length
    ? result.hotspots.map((h) => [
        analysis.filename,
        result.mode,
        v.random_forest.status,
        v.resnet18.status,
        v.rule.status,
        h.id,
        h.x,
        h.y,
        h.w,
        h.h,
        h.area,
        h.fill,
        h.aspect,
        h.tmax,
        h.tmean,
        h.ring,
        h.dt,
        h.snr,
        h.severity,
        h.rf_prob,
        h.rf_label,
        h.cnn_prob,
        h.cnn_label,
      ])
    : [
        [
          analysis.filename,
          result.mode,
          v.random_forest.status,
          v.resnet18.status,
          v.rule.status,
          "",
          "",
          "",
          "",
          "",
          "",
          "",
          "",
          "",
          "",
          "",
          "",
          "",
          "NONE",
          "",
          "",
          "",
          "",
        ],
      ];

  const csv = [headers, ...rows].map((r) => r.map(escape).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  const safeName = (analysis.filename || "analysis").replace(/\.[^.]+$/, "");
  a.download = `${safeName}_hotspots.csv`;
  a.click();
  URL.revokeObjectURL(url);
}
