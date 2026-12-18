"""Stage 3: figures and tables for the report."""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RES = r"C:\Users\dell\hotspot_project\results"
ORDER = ["OK", "MINOR", "MODERATE", "CRITICAL"]
COLORS = ["#78c878", "#ffc83c", "#ff8c28", "#d23c3c"]

df = pd.read_csv(os.path.join(RES, "hotspot_report_delta.csv"))
hs = df[df.hotspot_id > 0].copy()

print("=" * 60)
print("DATASET: %d images, %d hotspots, %d clean images"
      % (df.file.nunique(), len(hs), df[df.severity == "NONE"].shape[0]))
print("=" * 60)

print("\n--- severity counts ---")
print(df.severity.value_counts().to_string())

print("\n--- hotspots per equipment class ---")
print(hs.groupby("class").size().to_string())

print("\n--- delta-T by class (C) ---")
print(hs.groupby("class").delta_T_C.agg(["count", "mean", "median", "max"]).round(2).to_string())

print("\n--- mean SNR by severity (dB) ---")
print(hs.groupby("severity").snr_dB.agg(["count", "mean"]).round(2).to_string())

print("\n--- local reference temperature (C) ---")
print(hs.ring_mean_C.describe().round(2).to_string())

# Figure 1: delta-T histogram with severity boundaries
plt.figure(figsize=(7, 4))
plt.hist(hs.delta_T_C, bins=50, color="#c44", edgecolor="k", linewidth=0.3)
ymax = plt.ylim()[1]
for v, l in [(5, "OK"), (10, "MINOR"), (20, "MODERATE")]:
    plt.axvline(v, ls="--", c="k", lw=1)
    plt.text(v, ymax * 0.92, " " + l, fontsize=8)
plt.xlabel("Local thermal contrast, delta-T (C)")
plt.ylabel("Hotspot count")
plt.title("Distribution of hotspot thermal contrast (n=%d)" % len(hs))
plt.tight_layout()
plt.savefig(os.path.join(RES, "fig1_deltaT_hist.png"), dpi=200)
plt.close()

# Figure 2: severity stacked by equipment class
piv = hs.pivot_table(index="class", columns="severity",
                     values="hotspot_id", aggfunc="count").fillna(0)
cols = [c for c in ORDER if c in piv.columns]
cmap = [COLORS[ORDER.index(c)] for c in cols]
piv[cols].plot(kind="bar", stacked=True, figsize=(8, 4.5), color=cmap)
plt.ylabel("Hotspot count")
plt.title("Severity distribution by equipment class")
plt.xticks(rotation=20, ha="right")
plt.xlabel("")
plt.tight_layout()
plt.savefig(os.path.join(RES, "fig2_severity_by_class.png"), dpi=200)
plt.close()

# Figure 3: delta-T vs SNR
plt.figure(figsize=(6.5, 4.5))
for s, c in zip(ORDER, COLORS):
    d = hs[hs.severity == s]
    if len(d):
        plt.scatter(d.delta_T_C, d.snr_dB, s=12, alpha=0.5, c=c, label=s)
plt.axhline(3.20, ls=":", c="k", lw=1)
plt.text(plt.xlim()[1] * 0.55, 3.6, "raw-image SNR baseline (Usamentiaga 2014)", fontsize=7)
plt.xlabel("Local thermal contrast, delta-T (C)")
plt.ylabel("SNR (dB), Usamentiaga Eq. 26")
plt.title("Thermal contrast vs detection SNR")
plt.legend(fontsize=8)
plt.tight_layout()
plt.savefig(os.path.join(RES, "fig3_deltaT_vs_snr.png"), dpi=200)
plt.close()

# Figure 4: method comparison
try:
    o = pd.read_csv(os.path.join(RES, "hotspot_report_otsu.csv"))
    oh = o[o.hotspot_id > 0]
    comp = pd.DataFrame({
        s: [len(hs[hs.severity == s]), len(oh[oh.severity == s])] for s in ORDER
    }, index=["Delta-T threshold", "Otsu threshold"])
    comp.plot(kind="bar", figsize=(7, 4.5), color=COLORS)
    plt.ylabel("Hotspot count")
    plt.title("Severity distribution: delta-T vs Otsu thresholding")
    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig(os.path.join(RES, "fig4_method_comparison.png"), dpi=200)
    plt.close()

    tbl = pd.DataFrame({
        "metric": ["images processed", "images with >=1 hotspot", "hotspots detected",
                   "mean delta-T (C)", "median delta-T (C)", "mean SNR (dB)",
                   "mean local reference (C)"],
        "Delta-T threshold": [df.file.nunique(), hs.file.nunique(), len(hs),
                              round(hs.delta_T_C.mean(), 2), round(hs.delta_T_C.median(), 2),
                              round(hs.snr_dB.mean(), 2), round(hs.ring_mean_C.mean(), 2)],
        "Otsu threshold": [o.file.nunique(), oh.file.nunique(), len(oh),
                           round(oh.delta_T_C.mean(), 2), round(oh.delta_T_C.median(), 2),
                           round(oh.snr_dB.mean(), 2), round(oh.ring_mean_C.mean(), 2)]})
    tbl.to_csv(os.path.join(RES, "table1_method_comparison.csv"), index=False)
    print("\n--- method comparison ---")
    print(tbl.to_string(index=False))
except FileNotFoundError:
    print("\n(otsu report not found, skipping comparison)")

# Tables
hs.groupby("class").delta_T_C.describe().round(2) \
  .to_csv(os.path.join(RES, "table2_class_stats.csv"))

hs.nlargest(25, "delta_T_C")[["class", "file", "max_C", "ring_mean_C",
                               "delta_T_C", "severity", "area_px", "snr_dB"]] \
  .to_csv(os.path.join(RES, "table3_worst_cases.csv"), index=False)

sev = df.severity.value_counts().reindex(["NONE"] + ORDER).fillna(0).astype(int)
sev.to_csv(os.path.join(RES, "table4_severity_counts.csv"), header=["count"])

print("\n" + "=" * 60)
print("written to results\\:")
for f in ["fig1_deltaT_hist.png", "fig2_severity_by_class.png",
          "fig3_deltaT_vs_snr.png", "fig4_method_comparison.png",
          "table1_method_comparison.csv", "table2_class_stats.csv",
          "table3_worst_cases.csv", "table4_severity_counts.csv"]:
    p = os.path.join(RES, f)
    print("  %s %s" % ("OK " if os.path.exists(p) else "-- ", f))
print("=" * 60)
