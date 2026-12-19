"""Step 2: extract the embedded visible image, orient it, crop it to the thermal field of view,
save as JPG next to your thermal cache (same class/name layout). Resumable.

    python extract_visible.py --data DATA --cache CACHE_V2 --out RGB_DIR --fov_scale 0.8 --overlay 20
Check RGB_DIR\\_overlay\\*.jpg. If thermal edges do not line up with visible edges, change
--fov_scale (smaller = zoom in more) and --dx / --dy (fractions of image width/height), delete RGB_DIR, rerun.
"""
import os, glob, argparse, traceback
import numpy as np, cv2
from flir_rgb import get_rgb, find_exiftool


def match_orientation(rgb, shape):
    th, tw = shape
    if (th > tw) != (rgb.shape[0] > rgb.shape[1]):
        rgb = np.rot90(rgb, k=-1)
    return np.ascontiguousarray(rgb)


def crop_to_thermal_fov(rgb, shape, scale, dx, dy):
    th, tw = shape
    h, w = rgb.shape[:2]
    scale = min(scale, 1.0)
    cw = w * scale
    ch = cw * th / tw
    if ch > h * scale:
        ch = h * scale
        cw = ch * tw / th
    cw, ch = int(round(cw)), int(round(ch))
    x0 = int(round(w / 2 + dx * w - cw / 2))
    y0 = int(round(h / 2 + dy * h - ch / 2))
    x0 = max(0, min(x0, w - cw))
    y0 = max(0, min(y0, h - ch))
    return rgb[y0:y0 + ch, x0:x0 + cw]


def overlay(t, rgb_bgr):
    v = t[t > -10]
    lo = float(np.percentile(v, 1)) if v.size else float(t.min())
    g = np.clip((t - lo) / max(float(t.max()) - lo, 1e-6), 0, 1)
    th = cv2.applyColorMap((g * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    th = cv2.resize(th, (rgb_bgr.shape[1], rgb_bgr.shape[0]), interpolation=cv2.INTER_CUBIC)
    return cv2.addWeighted(th, 0.5, rgb_bgr, 0.5, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--cache", required=True, help="thermal cache_v2 (orientation already fixed)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fov_scale", type=float, default=0.8)
    ap.add_argument("--dx", type=float, default=0.0)
    ap.add_argument("--dy", type=float, default=0.0)
    ap.add_argument("--out_scale", type=int, default=2, help="saved visible size = thermal size x this")
    ap.add_argument("--overlay", type=int, default=20, help="how many alignment overlays to save")
    a = ap.parse_args()

    et = find_exiftool()
    print('exiftool:', et)
    files = sorted(glob.glob(os.path.join(a.data, "**", "*.jpg"), recursive=True) +
                   glob.glob(os.path.join(a.data, "**", "*.JPG"), recursive=True))
    print("found %d jpg files" % len(files))
    failed, shown, n_over = [], False, 0
    for n, p in enumerate(files, 1):
        cls = os.path.basename(os.path.dirname(p))
        name = os.path.splitext(os.path.basename(p))[0]
        npy = os.path.join(a.cache, cls, name + ".npy")
        out = os.path.join(a.out, cls, name + ".jpg")
        if not os.path.exists(npy) or os.path.exists(out):
            continue
        try:
            t = np.load(npy)
            rgb = get_rgb(p, et)
            if rgb is None:
                raise RuntimeError("no embedded visible image")
            rgb = match_orientation(rgb, t.shape)
            rgb = crop_to_thermal_fov(rgb, t.shape, a.fov_scale, a.dx, a.dy)
            rgb = cv2.resize(rgb, (t.shape[1] * a.out_scale, t.shape[0] * a.out_scale),
                             interpolation=cv2.INTER_CUBIC)
            bgr = rgb
            os.makedirs(os.path.dirname(out), exist_ok=True)
            cv2.imwrite(out, bgr)
            if n_over < a.overlay:
                od = os.path.join(a.out, "_overlay")
                os.makedirs(od, exist_ok=True)
                cv2.imwrite(os.path.join(od, "%s_%s.jpg" % (cls, name)), overlay(t, bgr))
                n_over += 1
        except Exception:
            failed.append(p)
            if not shown:
                traceback.print_exc(); shown = True
        if n % 100 == 0:
            print("  %d/%d" % (n, len(files)))
    if failed:
        os.makedirs(a.out, exist_ok=True)
        with open(os.path.join(a.out, "failed_rgb.txt"), "w") as f:
            f.write("\n".join(failed))
    print("done. failed: %d" % len(failed))


if __name__ == "__main__":
    main()
