"""Step 4: add visible-light features to every hotspot row.
    python features_rgb.py --features results\\hotspot_features.csv --cache CACHE_V2 --rgb RGB_DIR --out results\\hotspot_features_rgb.csv
New columns: v_ok, v_bright, v_spec, v_spec_ctx, v_tex, v_edge, v_sat
 v_spec     = fraction of near-white pixels inside the hotspot box (specular highlight / sun glint)
 v_spec_ctx = same for a wider surrounding window (a light source near the hotspot)
 v_tex      = Laplacian std (glossy surfaces are smooth)   v_edge = Canny edge density
"""
import os, argparse
import numpy as np, cv2, pandas as pd

VF = ["v_ok", "v_bright", "v_spec", "v_spec_ctx", "v_tex", "v_edge", "v_sat"]


def crop(img, f, x, y, w, h, m=0):
    H, W = img.shape[:2]
    x0, y0 = max(int((x - m) * f), 0), max(int((y - m) * f), 0)
    x1, y1 = min(int((x + w + m) * f), W), min(int((y + h + m) * f), H)
    return img[y0:y1, x0:x1]


def feats(rgb, tshape, r):
    f = rgb.shape[1] / tshape[1]
    c = crop(rgb, f, r["x"], r["y"], r["w"], r["h"])
    cc = crop(rgb, f, r["x"], r["y"], r["w"], r["h"], m=r["w"] + r["h"])
    if c.size == 0 or cc.size == 0:
        return [0] + [0.0] * 6
    gray = cv2.cvtColor(c, cv2.COLOR_BGR2GRAY)
    grayc = cv2.cvtColor(cc, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
    return [1, float(gray.mean()) / 255, float((gray > 240).mean()), float((grayc > 240).mean()),
            float(cv2.Laplacian(gray, cv2.CV_64F).std()),
            float((cv2.Canny(gray, 80, 160) > 0).mean()), float(hsv[..., 1].mean()) / 255]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--rgb", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    df = pd.read_csv(a.features)
    out = []
    for _, r in df.iterrows():
        rp = os.path.join(a.rgb, r["class"], r["image"] + ".jpg")
        npy = os.path.join(a.cache, r["class"], r["image"] + ".npy")
        rgb = cv2.imread(rp) if os.path.exists(rp) else None
        if rgb is None or not os.path.exists(npy):
            out.append([0] + [0.0] * 6)
            continue
        ts = np.load(npy, mmap_mode="r").shape
        out.append(feats(rgb, ts, r))
    res = pd.concat([df, pd.DataFrame(out, columns=VF)], axis=1)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    res.to_csv(a.out, index=False)
    print("wrote %s  rows=%d  with visible=%d" % (a.out, len(res), int(res.v_ok.sum())))


if __name__ == "__main__":
    main()
