"""Stage 4c: train and compare models on YOUR labels (hotspot-level), grouped by image.

    python train_model.py --features results\\hotspot_features.csv --labels results\\label_sheets\\labels.csv --out results\\model
"""
import os, argparse
import numpy as np, pandas as pd, joblib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import (precision_score, recall_score, f1_score, roc_auc_score,
                             confusion_matrix, ConfusionMatrixDisplay)

FEAT = ["area", "fill", "aspect", "cx_rel", "cy_rel", "tmax", "tmean", "ring", "dt", "snr", "ref", "img_max", "img_std"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rule_dt", type=float, default=10.0, help="rule baseline: fault if dT >= this")
    a = ap.parse_args()
    f = pd.read_csv(a.features)
    l = pd.read_csv(a.labels)[["uid", "label"]].dropna()
    d = f.merge(l, on="uid")
    d["label"] = d["label"].astype(int)
    print("labelled hotspots: %d  (fault=%d, harmless=%d)" % (len(d), d.label.sum(), (1 - d.label).sum()))
    if len(d) < 40 or d.label.nunique() < 2 or min(d.label.sum(), (1 - d.label).sum()) < 8:
        raise SystemExit("Need >=40 labelled rows with at least 8 of each class. Label more hotspots.")
    X, y, g = d[FEAT].values, d["label"].values, d["image"].values
    k = min(5, len(set(g)))
    cv = GroupKFold(n_splits=k)       # same image never in both train and test
    models = {
        "Rule (dT>=%.0f)" % a.rule_dt: None,
        "LogisticRegression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced")),
        "RandomForest": RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=0, min_samples_leaf=2),
    }
    os.makedirs(a.out, exist_ok=True)
    res, preds = [], {}
    for name, m in models.items():
        if m is None:
            p = (d["dt"].values >= a.rule_dt).astype(int); s = d["dt"].values
        else:
            s = cross_val_predict(m, X, y, cv=cv, groups=g, method="predict_proba")[:, 1]
            p = (s >= 0.5).astype(int)
        preds[name] = p
        res.append(dict(model=name, precision=precision_score(y, p, zero_division=0),
                        recall=recall_score(y, p, zero_division=0), f1=f1_score(y, p, zero_division=0),
                        auc=roc_auc_score(y, s)))
    r = pd.DataFrame(res).round(3)
    print(r.to_string(index=False))
    r.to_csv(os.path.join(a.out, "model_comparison.csv"), index=False)
    fig, ax = plt.subplots(1, len(models), figsize=(4 * len(models), 3.8))
    for axi, (name, p) in zip(ax, preds.items()):
        ConfusionMatrixDisplay(confusion_matrix(y, p), display_labels=["harmless", "fault"]).plot(ax=axi, colorbar=False)
        axi.set_title(name, fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "confusion_matrices.png"), dpi=150); plt.close(fig)
    rf = models["RandomForest"].fit(X, y)
    imp = pd.Series(rf.feature_importances_, index=FEAT).sort_values()
    fig, ax = plt.subplots(figsize=(5, 4)); imp.plot.barh(ax=ax); ax.set_title("RandomForest feature importance")
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "feature_importance.png"), dpi=150); plt.close(fig)
    joblib.dump(dict(model=rf, features=FEAT), os.path.join(a.out, "rf_model.joblib"))
    print("saved model + figures in", a.out)


if __name__ == "__main__":
    main()
