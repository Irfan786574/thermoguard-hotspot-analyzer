"""Stage 2: hotspot detection + severity classification on cached temperature arrays."""
import os, glob, csv, sys
import numpy as np
import cv2

CACHE = r"C:\Users\dell\hotspot_project\data\cache"
OUT   = r"C:\Users\dell\hotspot_project\output"
RES   = r"C:\Users\dell\hotspot_project\results"

MIN_VALID_TEMP     = -10.0   # below this is an emissivity/reflection artifact
REFERENCE_PCTILE   = 50      # scene reference percentile
DELTA_T_TRIGGER    = 1.0     # detection threshold above reference
MIN_BLOB_AREA      = 25      # px, reject sensor noise
MAX_BLOB_FRACTION  = 0.03    # reject blobs covering >3% of frame
MAX_VALID_TEMP = 100.0
MAX_PLAUSIBLE_DT = 60.0
MIN_LOCAL_CONTRAST = 2.5     # blob must exceed its own neighbourhood by this
MIN_FILL_RATIO     = 0.45    # blob must be compact, not a sprawling edge
RING_SIZE          = 21      # neighbourhood sampling window
MIN_RING_PIXELS    = 10      # valid ring pixels needed for a usable reference

SEVERITY = [(5.0,"OK",(120,200,120)),
            (10.0,"MINOR",(60,200,255)),
            (20.0,"MODERATE",(40,140,255)),
            (1e9,"CRITICAL",(60,60,255))]

def classify(d):
    for lim, lab, col in SEVERITY:
        if d < lim:
            return lab, col
    return SEVERITY[-1][1], SEVERITY[-1][2]

def preprocess(t):
    return cv2.bilateralFilter(np.clip(t, MIN_VALID_TEMP, None).astype(np.float32), 5, 2.0, 2.0)

def reference(t):
    v = t[t > MIN_VALID_TEMP]
    return float(np.percentile(v, REFERENCE_PCTILE)) if v.size else float(np.median(t))

def detect(t, method="delta"):
    ref = reference(t)
    if method == "otsu":
        v = t[t > MIN_VALID_TEMP]
        lo = float(v.min()) if v.size else float(t.min())
        hi = float(t.max())
        g = np.clip((t-lo)/max(hi-lo,1e-6)*255, 0, 255).astype(np.uint8)
        _, mask = cv2.threshold(g, 0, 1, cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    else:
        mask = (t >= ref + DELTA_T_TRIGGER).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
    n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
    hs = []
    for i in range(1, n):
        a = int(stats[i, cv2.CC_STAT_AREA])
        if a < MIN_BLOB_AREA or a > MAX_BLOB_FRACTION*t.size:
            continue
        bw = int(stats[i, cv2.CC_STAT_WIDTH])
        bh = int(stats[i, cv2.CC_STAT_HEIGHT])
        fill = a / float(max(bw*bh, 1))
        if fill < MIN_FILL_RATIO:
            continue
        reg = t[lab == i]
        tmax = float(reg.max())
        tmean = float(reg.mean())
        blob = (lab == i).astype(np.uint8)
        ring = cv2.dilate(blob, np.ones((RING_SIZE, RING_SIZE), np.uint8)) - blob
        rv = t[ring.astype(bool)]
        rv = rv[(rv > ref - 10.0) & (rv > MIN_VALID_TEMP + 2.0)]
        if rv.size < MIN_RING_PIXELS:
            continue
        rmean = float(rv.mean())
        rstd = float(rv.std())
        snr = 20*np.log10(abs(tmean - rmean)/rstd) if rstd > 1e-6 else 0.0
        d = tmax - rmean
        if tmax > MAX_VALID_TEMP or d > MAX_PLAUSIBLE_DT:
            continue
        if d < MIN_LOCAL_CONTRAST:
            continue
        s, c = classify(d)
        hs.append(dict(x=int(stats[i,cv2.CC_STAT_LEFT]), y=int(stats[i,cv2.CC_STAT_TOP]),
                       w=bw, h=bh, area=a, tmax=tmax, tmean=tmean, ring=rmean,
                       dt=d, fill=fill, sev=s, col=c, snr=float(snr)))
    hs.sort(key=lambda z: z["dt"], reverse=True)
    return hs, ref

def annotate(t, hs, ref, scale=4):
    v = t[t > MIN_VALID_TEMP]
    lo = float(np.percentile(v,1)) if v.size else float(t.min())
    hi = float(t.max())
    norm = np.clip((t-lo)/max(hi-lo,1e-6), 0, 1)
    img = cv2.applyColorMap((norm*255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    for i, h in enumerate(hs, 1):
        x = h["x"]*scale
        y = h["y"]*scale
        w = h["w"]*scale
        hh = h["h"]*scale
        cv2.rectangle(img,(x,y),(x+w,y+hh),h["col"],2)
        txt = "%d: %.1fC d%.1f %s" % (i, h["tmax"], h["dt"], h["sev"])
        ty = y-6 if y > 20 else y+hh+16
        cv2.putText(img,txt,(x,ty),cv2.FONT_HERSHEY_SIMPLEX,0.45,(0,0,0),3,cv2.LINE_AA)
        cv2.putText(img,txt,(x,ty),cv2.FONT_HERSHEY_SIMPLEX,0.45,h["col"],1,cv2.LINE_AA)
    b = "ref %.1fC | local contrast >=%.1fC | %d hotspot(s)" % (ref, MIN_LOCAL_CONTRAST, len(hs))
    cv2.putText(img,b,(8,20),cv2.FONT_HERSHEY_SIMPLEX,0.5,(0,0,0),3,cv2.LINE_AA)
    cv2.putText(img,b,(8,20),cv2.FONT_HERSHEY_SIMPLEX,0.5,(255,255,255),1,cv2.LINE_AA)
    return img

def run(method="delta", save_images=True):
    files = sorted(glob.glob(os.path.join(CACHE,"**","*.npy"), recursive=True))
    print("processing %d cached arrays (method=%s)" % (len(files), method))
    rows = []
    for n, f in enumerate(files, 1):
        cls  = os.path.basename(os.path.dirname(f))
        name = os.path.splitext(os.path.basename(f))[0]
        t = preprocess(np.load(f))
        hs, ref = detect(t, method)
        if save_images and method == "delta":
            d = os.path.join(OUT, cls)
            os.makedirs(d, exist_ok=True)
            cv2.imwrite(os.path.join(d, name+".jpg"), annotate(t, hs, ref))
        if not hs:
            rows.append([cls,name,"%.2f"%ref,0,"","","","","NONE","",""])
        for i,h in enumerate(hs,1):
            rows.append([cls,name,"%.2f"%ref,i,"%.2f"%h["tmax"],"%.2f"%h["tmean"],
                         "%.2f"%h["ring"],"%.2f"%h["dt"],h["sev"],h["area"],"%.2f"%h["snr"]])
        if n % 100 == 0:
            print("  %d/%d" % (n, len(files)))
    os.makedirs(RES, exist_ok=True)
    p = os.path.join(RES, "hotspot_report_%s.csv" % method)
    with open(p,"w",newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["class","file","reference_C","hotspot_id","max_C","mean_C",
                    "ring_mean_C","delta_T_C","severity","area_px","snr_dB"])
        w.writerows(rows)
    print("wrote %s (%d rows)" % (p, len(rows)))
    cnt = {}
    for r in rows:
        cnt[r[8]] = cnt.get(r[8],0)+1
    imgs_with = len(set(r[1] for r in rows if r[8] != "NONE"))
    print("images with >=1 hotspot: %d / %d" % (imgs_with, len(files)))
    print("severity distribution:")
    for k in ["NONE","OK","MINOR","MODERATE","CRITICAL"]:
        if k in cnt:
            print("  %-9s %d" % (k, cnt[k]))

if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "delta")
