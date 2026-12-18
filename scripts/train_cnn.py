"""Stage 5: fine-tune a pretrained ResNet18 on hotspot crops (transfer learning), compare with RandomForest.

    python train_cnn.py --cache C:\\hotspot_project\\data\\cache_v2 ^
        --features C:\\hotspot_project\\results\\hotspot_features.csv ^
        --labels C:\\hotspot_project\\results\\label_sheets_all\\labels.csv ^
        --out C:\\hotspot_project\\results\\cnn

First run downloads the ImageNet weights (~45 MB) automatically and caches them.
Same 5-fold GroupKFold (by image) as train_model.py, so the numbers are directly comparable.
Use --no_pretrained only for offline testing (random weights, much worse).
"""
import os, argparse, time
import numpy as np, pandas as pd, cv2
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch, torch.nn as nn
from torch.utils.data import Dataset, DataLoader
import torchvision
from torchvision import transforms as T
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
                             roc_auc_score, confusion_matrix, ConfusionMatrixDisplay)
from train_model import FEAT

MIN_VALID = -10.0
MARGIN = 12


def make_crop(t, r, size):
    """Same view you labelled: inferno colours, whole-image scale, white box, padded to a square."""
    H, W = t.shape
    x0, y0 = max(r["x"] - MARGIN, 0), max(r["y"] - MARGIN, 0)
    x1, y1 = min(r["x"] + r["w"] + MARGIN, W), min(r["y"] + r["h"] + MARGIN, H)
    v = t[t > MIN_VALID]
    lo, hi = float(np.percentile(v, 1)), float(t.max())
    g = np.clip((t[y0:y1, x0:x1] - lo) / max(hi - lo, 1e-6), 0, 1)
    im = cv2.applyColorMap((g * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    cv2.rectangle(im, (r["x"] - x0, r["y"] - y0), (r["x"] - x0 + r["w"] - 1, r["y"] - y0 + r["h"] - 1), (255, 255, 255), 1)
    s = max(im.shape[:2])                       # pad (not squash) so shape information survives
    canvas = np.zeros((s, s, 3), np.uint8)
    canvas[:im.shape[0], :im.shape[1]] = im
    canvas = cv2.resize(canvas, (size, size), interpolation=cv2.INTER_NEAREST)
    return cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)


class Crops(Dataset):
    def __init__(self, imgs, labels, train):
        self.imgs, self.labels = imgs, labels
        norm = T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
        aug = [T.RandomHorizontalFlip(), T.RandomAffine(degrees=5, translate=(0.05, 0.05))] if train else []
        self.tf = T.Compose([T.ToPILImage()] + aug + [T.ToTensor(), norm])

    def __len__(self):
        return len(self.imgs)

    def __getitem__(self, i):
        return self.tf(self.imgs[i]), self.labels[i]


def new_model(pretrained):
    w = torchvision.models.ResNet18_Weights.DEFAULT if pretrained else None
    m = torchvision.models.resnet18(weights=w)
    m.fc = nn.Linear(m.fc.in_features, 2)      # new 2-way head: harmless / fault
    return m


def fit(model, imgs, y, epochs, lr, dev, bs=32):
    pos = max(int(y.sum()), 1)
    wts = torch.tensor([1.0, (len(y) - pos) / pos], dtype=torch.float32).to(dev)
    lossf = nn.CrossEntropyLoss(weight=wts)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    dl = DataLoader(Crops(imgs, y, True), batch_size=bs, shuffle=True)
    model.to(dev).train()
    for ep in range(epochs):
        tot = 0.0
        for xb, yb in dl:
            xb, yb = xb.to(dev), torch.as_tensor(yb).to(dev)
            opt.zero_grad(); loss = lossf(model(xb), yb); loss.backward(); opt.step()
            tot += loss.item() * len(yb)
        print("    epoch %d/%d  loss %.3f" % (ep + 1, epochs, tot / len(y)), flush=True)


@torch.no_grad()
def predict(model, imgs, dev):
    model.to(dev).eval()
    dl = DataLoader(Crops(imgs, np.zeros(len(imgs), int), False), batch_size=64)
    return np.concatenate([torch.softmax(model(xb.to(dev)), 1)[:, 1].cpu().numpy() for xb, _ in dl])


def metrics(name, y, p, s):
    return dict(model=name, accuracy=accuracy_score(y, p), precision=precision_score(y, p, zero_division=0),
                recall=recall_score(y, p, zero_division=0), f1=f1_score(y, p, zero_division=0), auc=roc_auc_score(y, s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True); ap.add_argument("--features", required=True)
    ap.add_argument("--labels", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=8); ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--size", type=int, default=112); ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--no_pretrained", action="store_true")
    a = ap.parse_args()
    torch.manual_seed(0); np.random.seed(0)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    print("device:", dev, "| pretrained:", not a.no_pretrained)

    f = pd.read_csv(a.features)
    l = pd.read_csv(a.labels)[["uid", "label"]].dropna()
    d = f.merge(l, on="uid").reset_index(drop=True)      # same merge as train_model.py -> same order/folds
    d["label"] = d["label"].astype(int)
    print("labelled hotspots: %d (fault=%d)" % (len(d), d.label.sum()))
    cache_arr = {}
    imgs = []
    for _, r in d.iterrows():
        k = (r["class"], r["image"])
        if k not in cache_arr:
            cache_arr[k] = np.load(os.path.join(a.cache, k[0], k[1] + ".npy"))
        imgs.append(make_crop(cache_arr[k], r, a.size))
    imgs = np.stack(imgs); y = d["label"].values; g = d["image"].values

    oof = np.zeros(len(d))
    cv = GroupKFold(n_splits=min(a.folds, len(set(g))))
    t0 = time.time()
    for k, (tr, te) in enumerate(cv.split(imgs, y, g), 1):
        print("fold %d/%d  (train %d, test %d)" % (k, cv.get_n_splits(), len(tr), len(te)), flush=True)
        m = new_model(not a.no_pretrained)
        fit(m, imgs[tr], y[tr], a.epochs, a.lr, dev)
        oof[te] = predict(m, imgs[te], dev)
    print("cross-validation took %.1f min" % ((time.time() - t0) / 60))

    X = d[FEAT].values
    rf = RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=0, min_samples_leaf=2)
    rf_s = cross_val_predict(rf, X, y, cv=cv, groups=g, method="predict_proba")[:, 1]
    rule_s = d["dt"].values
    res = [metrics("Rule (dT>=10)", y, (rule_s >= 10).astype(int), rule_s),
           metrics("RandomForest", y, (rf_s >= .5).astype(int), rf_s),
           metrics("ResNet18 (%s)" % ("random init" if a.no_pretrained else "pretrained"), y, (oof >= .5).astype(int), oof)]
    r = pd.DataFrame(res).round(3)
    print(r.to_string(index=False))
    os.makedirs(a.out, exist_ok=True)
    r.to_csv(os.path.join(a.out, "cnn_comparison.csv"), index=False)
    pd.DataFrame(dict(uid=d.uid, label=y, p_cnn=oof, p_rf=rf_s)).to_csv(os.path.join(a.out, "cnn_oof_predictions.csv"), index=False)
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.8))
    for axi, (nm, p) in zip(ax, [("Rule", (rule_s >= 10)), ("RandomForest", rf_s >= .5), ("ResNet18", oof >= .5)]):
        ConfusionMatrixDisplay(confusion_matrix(y, p.astype(int)), display_labels=["harmless", "fault"]).plot(ax=axi, colorbar=False)
        axi.set_title(nm, fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "cnn_confusion_matrices.png"), dpi=150); plt.close(fig)

    print("training final model on all labelled hotspots...")
    m = new_model(not a.no_pretrained)
    fit(m, imgs, y, a.epochs, a.lr, dev)
    torch.save(m.state_dict(), os.path.join(a.out, "resnet18_hotspot.pt"))
    print("saved results + resnet18_hotspot.pt in", a.out)


if __name__ == "__main__":
    main()
