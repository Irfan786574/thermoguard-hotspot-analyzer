"""make_video_cnn.py - rule vs RandomForest vs ResNet18 side by side -> MP4"""
import os, glob, argparse, random
from itertools import zip_longest
import numpy as np, cv2, joblib, torch, torch.nn as nn, torchvision
from torchvision import transforms as T
import detect as D
from predict import verdict
from train_cnn import make_crop
from make_video import compose, colorize, card, put, PX, PY, PW, PH, RED, GREEN, WHITE, GREY

ORANGE = (0, 165, 255)
TF = T.Compose([T.ToPILImage(), T.ToTensor(),
                T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])


def load_cnn(path):
    m = torchvision.models.resnet18(weights=None)
    m.fc = nn.Linear(m.fc.in_features, 2)
    m.load_state_dict(torch.load(path, map_location="cpu"))
    return m.eval()


@torch.no_grad()
def cnn_probs(model, t_raw, hs, size):
    if not hs:
        return []
    x = torch.stack([TF(make_crop(t_raw, h, size)) for h in hs])
    return torch.softmax(model(x), 1)[:, 1].numpy().tolist()


def analyse(f, rf, cnn, size):
    t_raw = np.load(f)
    status, out = verdict(t_raw, rf)
    hs = [h for _, h in out]
    prf = [p for p, _ in out]
    pcnn = cnn_probs(cnn, t_raw, hs, size)
    return dict(f=f, t_raw=t_raw, hs=hs, prf=prf, pcnn=pcnn,
                rf_fault=bool(prf and max(prf) >= 0.5),
                cnn_fault=bool(pcnn and max(pcnn) >= 0.5),
                maxdt=max([h["dt"] for h in hs], default=0.0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=r"..\data\cache_v2")
    ap.add_argument("--rf", default=r"..\results\model\rf_model.joblib")
    ap.add_argument("--cnn", default=r"..\results\cnn\resnet18_hotspot.pt")
    ap.add_argument("--out", default=r"..\results\hotspot_demo_cnn.mp4")
    ap.add_argument("--size", type=int, default=112)
    ap.add_argument("--fps", type=int, default=15)
    ap.add_argument("--hold", type=float, default=2.5)
    ap.add_argument("--n_both", type=int, default=4, help="both models say FAULT")
    ap.add_argument("--n_disagree", type=int, default=4, help="models disagree")
    ap.add_argument("--n_contrast", type=int, default=3, help="rule CRITICAL, both say OK")
    ap.add_argument("--n_ok", type=int, default=2, help="clean images")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()

    rf = joblib.load(a.rf)
    cnn = load_cnn(a.cnn)
    files = sorted(glob.glob(os.path.join(a.cache, "**", "*.npy"), recursive=True))
    random.Random(1).shuffle(files)
    quota = dict(both=a.n_both, dis=a.n_disagree, con=a.n_contrast, ok=a.n_ok)
    got = dict(both=[], dis=[], con=[], ok=[])
    print("selecting images (scoring with both models) ...")
    for f in files:
        if all(len(got[k]) >= quota[k] for k in quota):
            break
        r = analyse(f, rf, cnn, a.size)
        if r["rf_fault"] and r["cnn_fault"]:
            k = "both"
        elif r["rf_fault"] != r["cnn_fault"]:
            k = "dis"
        elif r["maxdt"] >= 20:
            k = "con"
        elif r["maxdt"] < 10:
            k = "ok"
        else:
            continue
        if len(got[k]) < quota[k]:
            got[k].append(r)
    print({k: len(v) for k, v in got.items()})
    seq = [x for grp in zip_longest(got["both"], got["dis"], got["con"], got["ok"]) for x in grp if x]
    if not seq:
        raise SystemExit("no images selected - check --cache")

    W, H = 1280, 720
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

    emit(card([("Thermal hotspot detection", 1.4),
               ("Rule  vs  RandomForest  vs  ResNet18", 0.9),
               ("%d frames replayed from FLIR dataset" % len(seq), 0.7)]), 2 * a.fps)

    n_img = n_rf = n_cnn = n_agree = 0
    for r in seq:
        tp = D.preprocess(r["t_raw"])
        cls = os.path.basename(os.path.dirname(r["f"]))
        name = os.path.splitext(os.path.basename(r["f"]))[0]
        im, s = colorize(tp)
        ih, iw = im.shape[:2]
        ox, oy = PX + (PW - iw) // 2, PY + (PH - ih) // 2
        hs, prf, pcnn = r["hs"], r["prf"], r["pcnn"]
        rule, rcol = D.classify(r["maxdt"]) if hs else ("NONE", GREY)
        rfv = "FAULT" if r["rf_fault"] else "OK"
        cv_ = "FAULT" if r["cnn_fault"] else "OK"
        agree = rfv == cv_
        base = [("Image: %s" % name, WHITE), ("Class: %s" % cls, WHITE),
                ("Hotspots found: %d" % len(hs), WHITE)]
        full = base + [("Rule verdict: %s" % rule, rcol),
                       ("RandomForest: %s (P=%.2f)" % (rfv, max(prf, default=0.0)), RED if rfv == "FAULT" else GREEN),
                       ("ResNet18: %s (P=%.2f)" % (cv_, max(pcnn, default=0.0)), RED if cv_ == "FAULT" else GREEN),
                       ("Models agree: %s" % ("YES" if agree else "NO"), GREEN if agree else ORANGE)]
        stats = ["Images processed: %d" % n_img, "RandomForest FAULT: %d" % n_rf,
                 "ResNet18 FAULT: %d" % n_cnn, "Models agreed: %d / %d" % (n_agree, n_img)]

        def sc(h):
            return int(h["x"] * s), int(h["y"] * s), int(h["w"] * s), int(h["h"] * s)

        rule_boxes = [(*sc(h), h["col"], "%d: dT %.1fC %s" % (i, h["dt"], h["sev"]))
                      for i, h in enumerate(hs, 1)]
        model_boxes = []
        for i, h in enumerate(hs, 1):
            a_, b_ = prf[i - 1] >= 0.5, pcnn[i - 1] >= 0.5
            col = RED if (a_ and b_) else GREEN if (not a_ and not b_) else ORANGE
            model_boxes.append((*sc(h), col, "%d: RF %.2f CNN %.2f" % (i, prf[i - 1], pcnn[i - 1])))
        if rfv == "FAULT" and cv_ == "FAULT":
            banner = ("FAULT DETECTED (both models)", RED)
        elif not agree:
            banner = ("MODELS DISAGREE: RF %s / ResNet %s" % (rfv, cv_), ORANGE)
        else:
            banner = ("NO FAULT" if hs else "NO HOTSPOTS - OK", GREEN)

        ns = max(int(a.fps * 0.8), 1)
        for k in range(ns):
            emit(compose(im, ox, oy, "SCANNING ...", base, stats, scan=(k + 1) / ns))
        emit(compose(im, ox, oy, "DETECTING HOTSPOTS (rule: delta-T)",
                     base + [("Rule verdict: %s" % rule, rcol)], stats, boxes=rule_boxes), int(a.fps))
        emit(compose(im, ox, oy, "CLASSIFYING (RandomForest + ResNet18)", full, stats,
                     boxes=model_boxes, banner=banner), int(a.fps * a.hold))
        n_img += 1
        n_rf += rfv == "FAULT"
        n_cnn += cv_ == "FAULT"
        n_agree += agree
        print("  %s/%s -> rule %s | RF %s (%.2f) | ResNet %s (%.2f)" %
              (cls, name, rule, rfv, max(prf, default=0.0), cv_, max(pcnn, default=0.0)))

    emit(card([("Summary", 1.4), ("Images processed: %d" % n_img, 0.9),
               ("RandomForest FAULT: %d   ResNet18 FAULT: %d" % (n_rf, n_cnn), 0.9),
               ("Models agreed on %d of %d images" % (n_agree, n_img), 0.9)]), 3 * a.fps)
    vw.release()
    if a.show:
        cv2.destroyAllWindows()
    print("saved", os.path.abspath(a.out))


if __name__ == "__main__":
    main()
