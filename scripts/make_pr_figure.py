import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import (precision_recall_curve, roc_curve, average_precision_score,
                             roc_auc_score, precision_score, recall_score, f1_score)

import os
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
d = pd.read_csv(R + r"\cnn\cnn_oof_predictions.csv")
f = pd.read_csv(R + r"\hotspot_features.csv")[["uid", "dt"]]
d = d.merge(f, on="uid", how="left")
print("hotspots:", len(d), "| missing dT:", int(d.dt.isna().sum()), "| faults:", int(d.label.sum()))
d["dt"] = d.dt.fillna(0)
y = d.label.values
S = {"Rule (dT)": d.dt.values, "RandomForest": d.p_rf.values, "ResNet18": d.p_cnn.values}
OP = {"Rule (dT)": 10.0, "RandomForest": 0.5, "ResNet18": 0.5}
col = {"Rule (dT)": "#888888", "RandomForest": "#1f77b4", "ResNet18": "#d62728"}

fig, ax = plt.subplots(1, 3, figsize=(16, 4.8))
for n, s in S.items():
    p, r, _ = precision_recall_curve(y, s)
    ax[0].plot(r, p, color=col[n], lw=1.8, label="%s (AP %.2f)" % (n, average_precision_score(y, s)))
    pred = s >= OP[n]
    ax[0].scatter(recall_score(y, pred), precision_score(y, pred, zero_division=0),
                  color=col[n], s=70, edgecolor="k", zorder=5)
ax[0].axhline(y.mean(), ls=":", c="k", lw=1)
ax[0].set_xlabel("Recall"); ax[0].set_ylabel("Precision")
ax[0].set_title("Precision-recall (dots = default threshold)", fontsize=10)
ax[0].set_xlim(0, 1.02); ax[0].set_ylim(0, 1.02); ax[0].legend(fontsize=8, loc="lower left")

for n, s in S.items():
    fpr, tpr, _ = roc_curve(y, s)
    ax[1].plot(fpr, tpr, color=col[n], lw=1.8, label="%s (AUC %.3f)" % (n, roc_auc_score(y, s)))
ax[1].plot([0, 1], [0, 1], ":", c="k", lw=1)
ax[1].set_xlabel("False positive rate"); ax[1].set_ylabel("True positive rate")
ax[1].set_title("ROC", fontsize=10); ax[1].legend(fontsize=8, loc="lower right")

ths = np.round(np.arange(0.05, 0.96, 0.05), 2)
rows = []
for n in ["RandomForest", "ResNet18"]:
    s = S[n]
    pr = [precision_score(y, s >= t, zero_division=0) for t in ths]
    rc = [recall_score(y, s >= t) for t in ths]
    ax[2].plot(ths, rc, color=col[n], lw=1.8, label=n + " recall")
    ax[2].plot(ths, pr, color=col[n], lw=1.8, ls="--", label=n + " precision")
    for t, p_, r_ in zip(ths, pr, rc):
        rows.append(dict(model=n, threshold=t, precision=round(p_, 3), recall=round(r_, 3),
                         f1=round(f1_score(y, s >= t), 3)))
ax[2].axvline(0.5, ls=":", c="k", lw=1)
ax[2].set_xlabel("Decision threshold"); ax[2].set_title("Threshold sweep", fontsize=10)
ax[2].set_ylim(0, 1.02); ax[2].legend(fontsize=7, loc="lower center", ncol=2)
fig.tight_layout()
fig.savefig(R + r"\fig5_pr_roc.png", dpi=200); plt.close(fig)
pd.DataFrame(rows).to_csv(R + r"\table7_threshold_sweep.csv", index=False)

print("\nDefault operating points")
for n, s in S.items():
    pred = s >= OP[n]
    print("  %-13s precision %.3f  recall %.3f  F1 %.3f  AP %.3f  AUC %.3f" % (
        n, precision_score(y, pred, zero_division=0), recall_score(y, pred), f1_score(y, pred),
        average_precision_score(y, s), roc_auc_score(y, s)))

grid = np.round(np.arange(0.01, 0.99, 0.01), 2)
cr = recall_score(y, S["ResNet18"] >= 0.5)
cp = precision_score(y, S["ResNet18"] >= 0.5)
rf_t = max([t for t in grid if recall_score(y, S["RandomForest"] >= t) >= cr], default=None)
cn_t = max([t for t in grid if precision_score(y, S["ResNet18"] >= t, zero_division=0) >=
            precision_score(y, S["RandomForest"] >= 0.5, zero_division=0)], default=None)
print("\nMatching the ResNet18 recall (%.3f):" % cr)
if rf_t is not None:
    p_ = precision_score(y, S["RandomForest"] >= rf_t)
    print("  RandomForest at threshold %.2f -> precision %.3f (ResNet18 at 0.50: %.3f)" % (rf_t, p_, cp))
else:
    print("  RandomForest cannot reach that recall")
print("Matching the RandomForest precision at 0.50:")
if cn_t is not None:
    print("  ResNet18 at threshold %.2f -> recall %.3f (RandomForest at 0.50: %.3f)" % (
        cn_t, recall_score(y, S["ResNet18"] >= cn_t), recall_score(y, S["RandomForest"] >= 0.5)))
print("\nwrote fig5_pr_roc.png and table7_threshold_sweep.csv in", R)
