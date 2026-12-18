"""Stage 4b: make contact sheets so YOU can label hotspots, plus a labels.csv template.

    python label_sheet.py --cache CACHE --features results\\hotspot_features.csv --out results\\label_sheets --n 300
Then open each sheet PNG, and in labels.csv fill the 'label' column:
    1 = looks like a REAL thermal fault (compact, hot component, joint/connector, clear heat source)
    0 = harmless (sun/reflection, sky edge, equipment hot by design, noise, marker/artifact)
    leave blank if unsure (blank rows are ignored in training)
"""
import os, argparse, csv
import numpy as np, cv2, pandas as pd
import detect as D

COLS, ROWS, TILE = 4, 3, 220


def tile(t, r, uid):
    H, W = t.shape
    m = 12
    x0, y0 = max(r["x"] - m, 0), max(r["y"] - m, 0)
    x1, y1 = min(r["x"] + r["w"] + m, W), min(r["y"] + r["h"] + m, H)
    crop = t[y0:y1, x0:x1]
    v = t[t > D.MIN_VALID_TEMP]
    lo, hi = float(np.percentile(v, 1)), float(t.max())
    g = np.clip((crop - lo) / max(hi - lo, 1e-6), 0, 1)
    im = cv2.applyColorMap((g * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    s = (TILE - 30) / max(im.shape[:2])
    im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST)
    cv2.rectangle(im, (int((r["x"] - x0) * s), int((r["y"] - y0) * s)),
                  (int((r["x"] - x0 + r["w"]) * s), int((r["y"] - y0 + r["h"]) * s)), (255, 255, 255), 1)
    canvas = np.zeros((TILE, TILE, 3), np.uint8)
    canvas[:im.shape[0], :im.shape[1]] = im
    cv2.putText(canvas, "%s dT%.1f" % (uid.split("/")[-1], r["dt"]), (3, TILE - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--features", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=300)
    a = ap.parse_args()
    df = pd.read_csv(a.features)
    if df.empty:
        raise SystemExit("no hotspots in features file")
    # stratified-ish sample: equal share per class, random within class (fixed seed)
    per = max(a.n // df["class"].nunique(), 1)
    df = pd.concat([g.sample(min(len(g), per), random_state=0) for _, g in df.groupby("class")],
                   ignore_index=True)
    os.makedirs(a.out, exist_ok=True)
    per_sheet = COLS * ROWS
    for s in range(0, len(df), per_sheet):
        chunk = df.iloc[s:s + per_sheet]
        sheet = np.zeros((ROWS * TILE, COLS * TILE, 3), np.uint8)
        for k, (_, r) in enumerate(chunk.iterrows()):
            t = D.preprocess(np.load(os.path.join(a.cache, r["class"], r["image"] + ".npy")))
            sheet[(k // COLS) * TILE:(k // COLS + 1) * TILE, (k % COLS) * TILE:(k % COLS + 1) * TILE] = tile(t, r, r["uid"])
        cv2.imwrite(os.path.join(a.out, "sheet_%03d.png" % (s // per_sheet + 1)), sheet)
    lab = df[["uid", "class", "image", "hid", "dt", "tmax"]].copy()
    lab["label"] = ""
    lab.to_csv(os.path.join(a.out, "labels.csv"), index=False)
    print("wrote %d tiles on %d sheets + labels.csv in %s" % (len(df), (len(df) + per_sheet - 1) // per_sheet, a.out))


if __name__ == "__main__":
    main()
