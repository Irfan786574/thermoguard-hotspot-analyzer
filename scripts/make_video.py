"""make_video.py - simulate the thermal camera scanning images and detecting hotspots -> MP4"""
import os, glob, argparse, random
from itertools import zip_longest
import numpy as np, cv2, joblib
import detect as D
from predict import verdict

W, H = 1280, 720
PX, PY, PW, PH = 20, 20, 880, 680
SX = 920
F = cv2.FONT_HERSHEY_SIMPLEX
RED, GREEN, WHITE, GREY, CYAN = (60, 60, 255), (120, 200, 120), (255, 255, 255), (170, 170, 170), (255, 255, 0)


def put(img, txt, org, sc=0.6, col=WHITE, th=1):
    cv2.putText(img, txt, org, F, sc, (0, 0, 0), th + 2, cv2.LINE_AA)
    cv2.putText(img, txt, org, F, sc, col, th, cv2.LINE_AA)


def colorize(tp):
    v = tp[tp > D.MIN_VALID_TEMP]
    lo = float(np.percentile(v, 1)) if v.size else float(tp.min())
    hi = float(tp.max())
    g = np.clip((tp - lo) / max(hi - lo, 1e-6), 0, 1)
    im = cv2.applyColorMap((g * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    s = min(PW / im.shape[1], PH / im.shape[0])
    return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC), s


def compose(im, ox, oy, status, lines, stats, boxes=(), scan=None, banner=None):
    c = np.full((H, W, 3), 22, np.uint8)
    disp = im.copy()
    if scan is not None:
        xs = min(int(scan * im.shape[1]), im.shape[1] - 1)
        disp[:, xs:] = disp[:, xs:] // 5
        cv2.line(disp, (xs, 0), (xs, im.shape[0] - 1), (0, 255, 0), 2)
    c[oy:oy + im.shape[0], ox:ox + im.shape[1]] = disp
    cv2.rectangle(c, (PX - 1, PY - 1), (PX + PW, PY + PH), (80, 80, 80), 1)
    for (x, y, w, h, col, txt) in boxes:
        X, Y = ox + x, oy + y
        cv2.rectangle(c, (X, Y), (X + w, Y + h), col, 2)
        put(c, txt, (X, Y - 6 if y > 20 else Y + h + 16), 0.5, col)
    if banner:
        cv2.rectangle(c, (PX, PY + PH - 50), (PX + PW, PY + PH), (0, 0, 0), -1)
        put(c, banner[0], (PX + 20, PY + PH - 15), 0.9, banner[1], 2)
    put(c, "THERMAL CAMERA SIMULATION", (SX, 40), 0.65, WHITE, 2)
    put(c, status, (SX, 80), 0.6, CYAN, 2)
    y = 130
    for ln, col in lines:
        put(c, ln, (SX, y), 0.55, col)
        y += 30
    y = H - 110
    for ln in stats:
        put(c, ln, (SX, y), 0.5, GREY)
        y += 26
    return c


def card(lines):
    c = np.full((H, W, 3), 22, np.uint8)
    y = 250
    for ln, sc in lines:
        put(c, ln, (80, y), sc, WHITE, 2)
        y += 60
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=r"..\data\cache_v2")
    ap.add_argument("--model", default=r"..\results\model\rf_model.joblib")
    ap.add_argument("--out", default=r"..\results\hotspot_demo.mp4")
    ap.add_argument("--fps", type=int, default=15)
    ap.add_argument("--hold", type=float, default=2.0, help="seconds to show the model decision")
    ap.add_argument("--n_fault", type=int, default=6)
    ap.add_argument("--n_contrast", type=int, default=4, help="rule says CRITICAL, model says OK")
    ap.add_argument("--n_ok", type=int, default=3)
    ap.add_argument("--show", action="store_true", help="also preview on screen")
    a = ap.parse_args()

    bundle = joblib.load(a.model)
    files = sorted(glob.glob(os.path.join(a.cache, "**", "*.npy"), recursive=True))
    random.Random(0).shuffle(files)
    fault, contrast, ok = [], [], []
    print("selecting images ...")
    for f in files:
        if len(fault) >= a.n_fault and len(contrast) >= a.n_contrast and len(ok) >= a.n_ok:
            break
        status, out = verdict(np.load(f), bundle)
        maxdt = max([h["dt"] for _, h in out], default=0.0)
        if status == "FAULT" and len(fault) < a.n_fault:
            fault.append(f)
        elif status == "OK" and maxdt >= 20 and len(contrast) < a.n_contrast:
            contrast.append(f)
        elif status == "OK" and maxdt < 10 and len(ok) < a.n_ok:
            ok.append(f)
    seq = [x for grp in zip_longest(fault, contrast, ok) for x in grp if x]
    print("fault=%d contrast=%d ok=%d" % (len(fault), len(contrast), len(ok)))
    if not seq:
        raise SystemExit("no images selected - check --cache")

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    vw = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), a.fps, (W, H))
    if not vw.isOpened():
        raise SystemExit("cannot open video writer")

    def emit(fr, n=1):
        for _ in range(n):
            vw.write(fr)
            if a.show:
                cv2.imshow("simulation", fr)
                cv2.waitKey(int(1000 / a.fps))

    emit(card([("Thermal hotspot detection", 1.4), ("Camera simulation on trained model", 0.9),
               ("%d frames replayed from FLIR dataset" % len(seq), 0.7)]), 2 * a.fps)

    n_img = n_fault = n_down = 0
    for f in seq:
        t_raw = np.load(f)
        tp = D.preprocess(t_raw)
        status, out = verdict(t_raw, bundle)
        cls = os.path.basename(os.path.dirname(f))
        name = os.path.splitext(os.path.basename(f))[0]
        im, s = colorize(tp)
        ih, iw = im.shape[:2]
        ox, oy = PX + (PW - iw) // 2, PY + (PH - ih) // 2
        hs = [h for _, h in out]
        maxdt = max([h["dt"] for h in hs], default=0.0)
        rule, rcol = D.classify(maxdt) if hs else ("NONE", GREY)
        bestp = max([p for p, _ in out], default=0.0)
        base = [("Image: %s" % name, WHITE), ("Class: %s" % cls, WHITE),
                ("Scene ref: %.1f C" % D.reference(tp), WHITE), ("Hotspots found: %d" % len(hs), WHITE)]
        stats = ["Images processed: %d" % n_img, "Model FAULT: %d" % n_fault,
                 "Rule CRITICAL downgraded by model: %d" % n_down]

        def sc(h):
            return int(h["x"] * s), int(h["y"] * s), int(h["w"] * s), int(h["h"] * s)

        rule_boxes = [(*sc(h), h["col"], "%d: dT %.1fC %s" % (i, h["dt"], h["sev"]))
                      for i, (p, h) in enumerate(out, 1)]
        model_boxes = [(*sc(h), RED if p >= 0.5 else GREEN,
                        ("%d: FAULT P=%.2f" if p >= 0.5 else "%d: harmless P=%.2f") % (i, p))
                       for i, (p, h) in enumerate(out, 1)]
        if status == "FAULT":
            banner = ("FAULT DETECTED", RED)
        elif hs:
            banner = ("NO FAULT - hotspots classified harmless", GREEN)
        else:
            banner = ("NO HOTSPOTS - OK", GREEN)

        ns = max(int(a.fps * 0.8), 1)
        for k in range(ns):
            emit(compose(im, ox, oy, "SCANNING ...", base, stats, scan=(k + 1) / ns))
        emit(compose(im, ox, oy, "DETECTING HOTSPOTS (rule: delta-T)",
                     base + [("Rule verdict: %s" % rule, rcol)], stats, boxes=rule_boxes), int(a.fps * 1.0))
        emit(compose(im, ox, oy, "CLASSIFYING (trained RandomForest)",
                     base + [("Rule verdict: %s" % rule, rcol),
                             ("Model verdict: %s (P=%.2f)" % (status, bestp), RED if status == "FAULT" else GREEN)],
                     stats, boxes=model_boxes, banner=banner), int(a.fps * a.hold))
        n_img += 1
        n_fault += status == "FAULT"
        n_down += (status == "OK" and rule == "CRITICAL")
        print("  %s/%s -> rule %s | model %s (P=%.2f)" % (cls, name, rule, status, bestp))

    emit(card([("Summary", 1.4), ("Images processed: %d" % n_img, 0.9),
               ("Model FAULT verdicts: %d" % n_fault, 0.9),
               ("Rule-CRITICAL hotspots downgraded by model: %d" % n_down, 0.9)]), 3 * a.fps)
    vw.release()
    if a.show:
        cv2.destroyAllWindows()
    print("saved", os.path.abspath(a.out))


if __name__ == "__main__":
    main()
