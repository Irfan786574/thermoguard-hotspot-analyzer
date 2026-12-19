"""Step 3: contact sheets with THERMAL | VISIBLE side by side so you can label reflections.
    python label_sheet_rgb.py --cache CACHE_V2 --rgb RGB_DIR --features results\\hotspot_features.csv --out results\\label_sheets_rgb --n 300
labels.csv 'label' column:
    1 = real thermal fault     0 = harmless (other)     2 = harmless REFLECTION (sun, shiny surface, lamp, glass)
    blank = unsure (ignored)
Run from the folder that has detect.py (v8).
"""
import os, argparse
import numpy as np, cv2, pandas as pd
import detect as D

COLS, ROWS, TILE = 2, 4, 220


def tile(t, rgb, r, uid):
    H, W = t.shape
    m = 12
    x0, y0 = max(r["x"] - m, 0), max(r["y"] - m, 0)
    x1, y1 = min(r["x"] + r["w"] + m, W), min(r["y"] + r["h"] + m, H)
    v = t[t > D.MIN_VALID_TEMP]
    lo, hi = float(np.percentile(v, 1)), float(t.max())
    g = np.clip((t[y0:y1, x0:x1] - lo) / max(hi - lo, 1e-6), 0, 1)
    th = cv2.applyColorMap((g * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    s = (TILE - 30) / max(th.shape[:2])
    th = cv2.resize(th, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST)
    cv2.rectangle(th, (int((r["x"] - x0) * s), int((r["y"] - y0) * s)),
                  (int((r["x"] - x0 + r["w"]) * s), int((r["y"] - y0 + r["h"]) * s)), (255, 255, 255), 1)
    left = np.zeros((TILE, TILE, 3), np.uint8)
    left[:th.shape[0], :th.shape[1]] = th
    right = np.zeros((TILE, TILE, 3), np.uint8)
    if rgb is not None:
        f = rgb.shape[1] / W
        vc = rgb[int(y0 * f):int(y1 * f), int(x0 * f):int(x1 * f)]
        if vc.size:
            s2 = (TILE - 30) / max(vc.shape[:2])
            vc = cv2.resize(vc, None, fx=s2, fy=s2, interpolation=cv2.INTER_AREA)
            right[:vc.shape[0], :vc.shape[1]] = vc
            cv2.rectangle(vc, (int((r["x"] - x0) * f * s2), int((r["y"] - y0) * f * s2)),
                          (int((r["x"] - x0 + r["w"]) * f * s2), int((r["y"] - y0 + r["h"]) * f * s2)),
                          (255, 255, 255), 1)
            right[:vc.shape[0], :vc.shape[1]] = vc
    canvas = np.hstack([left, right])
    cv2.putText(canvas, "%s dT%.1f" % (uid.split("/")[-1], r["dt"]), (3, TILE - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--rgb", required=True)
    ap.add_argument("--features", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=300)
    a = ap.parse_args()
    df = pd.read_csv(a.features)
    if df.empty:
        raise SystemExit("no hotspots in features file")
    per = max(a.n // df["class"].nunique(), 1)
    df = pd.concat([g.sample(min(len(g), per), random_state=0) for _, g in df.groupby("class")],
                   ignore_index=True)
    os.makedirs(a.out, exist_ok=True)
    per_sheet = COLS * ROWS
    for s in range(0, len(df), per_sheet):
        chunk = df.iloc[s:s + per_sheet]
        sheet = np.zeros((ROWS * TILE, COLS * 2 * TILE, 3), np.uint8)
        for k, (_, r) in enumerate(chunk.iterrows()):
            t = D.preprocess(np.load(os.path.join(a.cache, r["class"], r["image"] + ".npy")))
            rp = os.path.join(a.rgb, r["class"], r["image"] + ".jpg")
            rgb = cv2.imread(rp) if os.path.exists(rp) else None
            y, x = (k // COLS) * TILE, (k % COLS) * 2 * TILE
            sheet[y:y + TILE, x:x + 2 * TILE] = tile(t, rgb, r, r["uid"])
        cv2.imwrite(os.path.join(a.out, "sheet_%03d.png" % (s // per_sheet + 1)), sheet)
    lab = df[["uid", "class", "image", "hid", "dt", "tmax"]].copy()
    lab["label"] = ""
    lab.to_csv(os.path.join(a.out, "labels.csv"), index=False)
    print("wrote %d tiles on %d sheets + labels.csv in %s" % (len(df), (len(df) + per_sheet - 1) // per_sheet, a.out))


if __name__ == "__main__":
    main()
