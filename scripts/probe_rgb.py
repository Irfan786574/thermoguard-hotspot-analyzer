"""Step 1: do your FLIR JPGs contain an embedded visible-light image?
    python probe_rgb.py --data "C:\\...\\data\\public"
"""
import glob, os, argparse
from flir_rgb import get_rgb, find_exiftool

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--n", type=int, default=20)
a = ap.parse_args()
et = find_exiftool()
print("exiftool:", et)
files = sorted(glob.glob(os.path.join(a.data, "**", "*.jpg"), recursive=True))
step = max(len(files) // a.n, 1)
files = files[::step][:a.n]
ok = 0
for p in files:
    try:
        rgb = get_rgb(p, et)
        if rgb is None:
            print("NONE %-24s no embedded visible image" % os.path.basename(p))
        else:
            print("OK   %-24s visible=%s" % (os.path.basename(p), rgb.shape))
            ok += 1
    except Exception as e:
        print("FAIL %-24s %s" % (os.path.basename(p), repr(e)[:90]))
print("\n%d / %d have a usable visible image" % (ok, len(files)))
