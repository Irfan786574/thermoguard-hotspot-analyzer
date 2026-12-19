import os, pandas as pd, joblib
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
b = joblib.load(R + r"\model\rf_model.joblib")
f = pd.read_csv(R + r"\hotspot_features.csv")
f["p"] = b["model"].predict_proba(f[b["features"]].values)[:, 1]
print("model FAULT hotspots (P>=0.5):", int((f.p >= 0.5).sum()), "of", len(f))
c = f[f.dt >= 20]
print("rule CRITICAL (dT>=20):", len(c), "| of these the model calls FAULT:", int((c.p >= 0.5).sum()))
print()
print(f.sort_values("p", ascending=False).head(10)[["class", "image", "dt", "tmax", "ring", "p"]].round(2).to_string(index=False))
