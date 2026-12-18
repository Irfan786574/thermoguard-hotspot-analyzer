"""Stage 4a: turn every detected hotspot into one row of numbers (features) -> hotspot_features.csv
Also writes image_summary.csv (one row per image, rule-based verdict).

Run from the folder that contains your detect.py (v8):
    python features.py --cache "C:\\path\\to\\cache_v2" --out "C:\\path\\to\\results"
"""
import os, glob, argparse, csv
import numpy as np
import detect as D          # your detect.py (v8) -- we reuse its detector unchanged

FEATS = ["class", "image", "uid", "hid", "x", "y", "w", "h", "area", "fill", "aspect",
         "cx_rel", "cy_rel", "tmax", "tmean", "ring", "dt", "snr", "ref", "img_max", "img_std"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(a.cache, "**", "*.npy"), recursive=True))
    print("images:", len(files))
    rows, imgs = [], []
    for n, f in enumerate(files, 1):
        cls = os.path.basename(os.path.dirname(f))
        name = os.path.splitext(os.path.basename(f))[0]
        t = D.preprocess(np.load(f))
        hs, ref = D.detect(t, "delta")
        H, W = t.shape
        for i, h in enumerate(hs, 1):
            rows.append(dict(**{"class": cls}, image=name, uid="%s/%s#%d" % (cls, name, i), hid=i,
                             x=h["x"], y=h["y"], w=h["w"], h=h["h"], area=h["area"], fill=round(h["fill"], 3),
                             aspect=round(h["w"] / max(h["h"], 1), 3),
                             cx_rel=round((h["x"] + h["w"] / 2) / W, 3), cy_rel=round((h["y"] + h["h"] / 2) / H, 3),
                             tmax=round(h["tmax"], 2), tmean=round(h["tmean"], 2), ring=round(h["ring"], 2),
                             dt=round(h["dt"], 2), snr=round(h["snr"], 2), ref=round(ref, 2),
                             img_max=round(float(t.max()), 2), img_std=round(float(t.std()), 2)))
        worst = hs[0] if hs else None
        imgs.append([cls, name, round(ref, 2), len(hs),
                     round(worst["dt"], 2) if worst else "", worst["sev"] if worst else "NONE"])
        if n % 100 == 0:
            print("  %d/%d" % (n, len(files)))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "hotspot_features.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FEATS); w.writeheader(); w.writerows(rows)
    with open(os.path.join(a.out, "image_summary.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["class", "image", "reference_C", "n_hotspots", "worst_dT", "worst_severity"])
        w.writerows(imgs)
    print("hotspots: %d  | images with >=1: %d" % (len(rows), len(set(r["image"] for r in rows))))


if __name__ == "__main__":
    main()
