import flirimageextractor, traceback, glob, os
SRC = r"C:\Users\dell\hotspot_project\data\public"
imgs = sorted(glob.glob(os.path.join(SRC, "**", "*.jpg"), recursive=True))
print("total:", len(imgs))
f = flirimageextractor.FlirImageExtractor()
for idx in [0, 110, 124, 500]:
    p = imgs[idx]
    print("\n--- index %d: %s (%d bytes)" % (idx, os.path.basename(p), os.path.getsize(p)))
    try:
        f.process_image(p)
        t = f.get_thermal_np()
        print("OK", t.shape, round(float(t.min()),2), round(float(t.max()),2))
    except Exception:
        traceback.print_exc()