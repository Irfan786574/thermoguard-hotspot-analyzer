"""Stage 4d: final verdict for ONE image (OK / FAULT) using detect.py + trained RandomForest.

    python predict.py --npy "cache_v2\\Circuit Breakers\\FLIR2296.npy" --model results\\model\\rf_model.joblib
"""
import argparse
import numpy as np, joblib
import detect as D


def verdict(t_raw, bundle, thr=0.5):
    t = D.preprocess(t_raw)
    hs, ref = D.detect(t, "delta")
    H, W = t.shape
    out = []
    for h in hs:
        row = dict(area=h["area"], fill=h["fill"], aspect=h["w"] / max(h["h"], 1),
                   cx_rel=(h["x"] + h["w"] / 2) / W, cy_rel=(h["y"] + h["h"] / 2) / H,
                   tmax=h["tmax"], tmean=h["tmean"], ring=h["ring"], dt=h["dt"], snr=h["snr"],
                   ref=ref, img_max=float(t.max()), img_std=float(t.std()))
        p = float(bundle["model"].predict_proba([[row[k] for k in bundle["features"]]])[0, 1])
        out.append((p, h))
    out.sort(key=lambda z: -z[0])
    status = "FAULT" if out and out[0][0] >= thr else "OK"
    return status, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--npy", required=True); ap.add_argument("--model", required=True)
    a = ap.parse_args()
    s, o = verdict(np.load(a.npy), joblib.load(a.model))
    print("VERDICT:", s)
    for p, h in o:
        print("  P(fault)=%.2f  tmax=%.1fC  dT=%.1fC  rule-severity=%s" % (p, h["tmax"], h["dt"], h["sev"]))
