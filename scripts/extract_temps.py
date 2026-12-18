"""Stage 1: extract temperature arrays to .npy cache. Single process, resumable."""
import os, glob, time, traceback
import numpy as np
import logging
logging.getLogger().setLevel(logging.ERROR)
import flirimageextractor

SRC   = r"C:\Users\dell\hotspot_project\data\public"
CACHE = r"C:\Users\dell\hotspot_project\data\cache"

images = sorted(glob.glob(os.path.join(SRC, "**", "*.jpg"), recursive=True))
print("found %d images" % len(images))

fir = flirimageextractor.FlirImageExtractor()
ok = skip = fail = 0
failed = []
first_error = None
t0 = time.time()

for i, path in enumerate(images, 1):
    cls  = os.path.basename(os.path.dirname(path))
    name = os.path.splitext(os.path.basename(path))[0]
    outdir = os.path.join(CACHE, cls)
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, name + ".npy")
    if os.path.exists(out):
        skip += 1
        continue
    try:
        fir.process_image(path)
        t = fir.get_thermal_np()
        np.save(out, t.astype(np.float32))
        ok += 1
    except KeyboardInterrupt:
        print("interrupted by user")
        break
    except Exception:
        fail += 1
        failed.append(path)
        if first_error is None:
            first_error = traceback.format_exc()
    if i % 25 == 0:
        print("  [%d/%d] ok=%d skip=%d fail=%d  %.0fs" % (i, len(images), ok, skip, fail, time.time()-t0))

print("DONE ok=%d skip=%d fail=%d  (%.0fs)" % (ok, skip, fail, time.time()-t0))
if first_error:
    print("\nfirst error:\n" + first_error)
if failed:
    with open(os.path.join(CACHE, "failed.txt"), "w") as fh:
        fh.write("\n".join(failed))
    print("failed list: cache\\failed.txt")