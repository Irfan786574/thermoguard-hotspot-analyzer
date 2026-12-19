"""Step 5: does the visible image help? Compare thermal-only vs thermal+visible, grouped by image.
    python train_fusion.py --features results\\hotspot_features_rgb.csv --labels results\\label_sheets_rgb\\labels.csv --out results\\model_fusion
Labels: 1 = fault, 0 = harmless, 2 = harmless reflection (counted as 'not fault' for training).
Reports precision / recall / F1 / AUC and the REFLECTION FALSE-POSITIVE RATE (reflections predicted as fault).
"""
import os, argparse
import numpy as np, pandas as pd, joblib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix, ConfusionMatrixDisplay

FT = ["area", "fill", "aspect", "cx_rel", "cy_rel", "tmax", "tmean", "ring", "dt", "snr", "ref", "img_max", "img_std"]
FV = ["v_bright", "v_spec", "v_spec_ctx", "v_tex", "v_edge", "v_sat"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rule_dt", type=float, default=10.0)
    a = ap.parse_args()
    f = pd.read_csv(a.features)
    l = pd.read_csv(a.labels)[["uid", "label"]].dropna()
    d = f.merge(l, on="uid")
    d["label"] = d["label"].astype(int)
    d = d[d.v_ok == 1].reset_index(drop=True)       # only hotspots that have a visible crop
    y = (d.label == 1).astype(int).values
    refl = (d.label == 2).values
    g = d["image"].values
    print("labelled hotspots with visible: %d (fault=%d, harmless=%d, reflection=%d)"
          % (len(d), y.sum(), ((d.label == 0)).sum(), refl.sum()))
    if len(d) < 40 or min(y.sum(), (1 - y).sum()) < 8:
        raise SystemExit("Need >=40 labelled rows, at least 8 of each of fault / not-fault. Label more.")
    cv = GroupKFold(n_splits=min(5, len(set(g))))
    def rf():
        return RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=0, min_samples_leaf=2)
    sets = {"Rule (dT>=%.0f)" % a.rule_dt: None, "RF thermal only": FT, "RF thermal+visible": FT + FV}
    os.makedirs(a.out, exist_ok=True)
    res, preds = [], {}
    for name, cols in sets.items():
        if cols is None:
            s = d["dt"].values; p = (s >= a.rule_dt).astype(int)
        else:
            s = cross_val_predict(rf(), d[cols].values, y, cv=cv, groups=g, method="predict_proba")[:, 1]
            p = (s >= 0.5).astype(int)
        preds[name] = p
        res.append(dict(model=name, precision=precision_score(y, p, zero_division=0),
                        recall=recall_score(y, p, zero_division=0), f1=f1_score(y, p, zero_division=0),
                        auc=roc_auc_score(y, s),
                        reflection_FP_rate=(p[refl].mean() if refl.any() else np.nan)))
    r = pd.DataFrame(res).round(3)
    print(r.to_string(index=False))
    r.to_csv(os.path.join(a.out, "fusion_comparison.csv"), index=False)
    fig, ax = plt.subplots(1, len(sets), figsize=(4 * len(sets), 3.8))
    for axi, (name, p) in zip(ax, preds.items()):
        ConfusionMatrixDisplay(confusion_matrix(y, p), display_labels=["not fault", "fault"]).plot(ax=axi, colorbar=False)
        axi.set_title(name, fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "confusion_matrices_fusion.png"), dpi=150); plt.close(fig)
    cols = FT + FV
    m = rf().fit(d[cols].values, y)
    imp = pd.Series(m.feature_importances_, index=cols).sort_values()
    fig, ax = plt.subplots(figsize=(5, 5)); imp.plot.barh(ax=ax); ax.set_title("Fusion RF feature importance")
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "feature_importance_fusion.png"), dpi=150); plt.close(fig)
    joblib.dump(dict(model=m, features=cols), os.path.join(a.out, "rf_fusion.joblib"))
    print("saved in", a.out)


if __name__ == "__main__":
    main()
