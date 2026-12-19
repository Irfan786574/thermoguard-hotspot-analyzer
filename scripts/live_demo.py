import os, sys, time, glob
import numpy as np, cv2, joblib
from PIL import Image
import flirimageextractor
import detect as D
from predict import verdict
from extract_temps_v2 import fix_orientation

watch, model = sys.argv[1], sys.argv[2]
bundle = joblib.load(model)
fir = flirimageextractor.FlirImageExtractor()
seen = set()
print("watching", watch, "- press q in the window to quit")

while True:
    for p in sorted(glob.glob(os.path.join(watch, "*.jpg")) + glob.glob(os.path.join(watch, "*.JPG"))):
        if p in seen:
            continue
        time.sleep(0.5)
        seen.add(p)
        try:
            fir.process_image(p)
            t = fir.get_thermal_np()
            im = Image.open(p)
            t = fix_orientation(t, im.getexif().get(0x0112), im.size)
            t = np.ascontiguousarray(t).astype(np.float32)
            t0 = time.time()
            status, out = verdict(t, bundle)
            ms = (time.time() - t0) * 1000
            tp = D.preprocess(t)
            img = D.annotate(tp, [h for _, h in out], D.reference(tp))
            cv2.putText(img, "%s  (%.0f ms)" % (status, ms), (8, img.shape[0] - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                        (0, 0, 255) if status == "FAULT" else (0, 200, 0), 2, cv2.LINE_AA)
            cv2.imshow("FLIR live demo", img)
            print(os.path.basename(p), status, ["%.2f" % pr for pr, _ in out])
        except Exception as e:
            print("failed:", p, e)
    if cv2.waitKey(500) & 0xFF == ord("q"):
        break
cv2.destroyAllWindows()
