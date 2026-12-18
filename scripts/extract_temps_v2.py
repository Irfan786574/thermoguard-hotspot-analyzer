"""Stage 1 (v2): extract temperature arrays from FLIR JPGs -> .npy cache, with EXIF orientation fixed.

Usage (Windows, from your project folder):
    python extract_temps_v2.py --data "C:\\path\\to\\dataset" --cache "C:\\path\\to\\cache_v2"
Resumable: files already in the cache are skipped.
"""
import os, sys, glob, argparse, traceback
import numpy as np
from PIL import Image


def fix_orientation(t, exif_orient, jpg_size):
    """Rotate temperature array so it matches how the JPG looks on screen.
    exif_orient: EXIF tag 0x0112 value or None. jpg_size: (width, height) of the JPG."""
    if exif_orient == 6:
        return np.rot90(t, k=-1)
    if exif_orient == 8:
        return np.rot90(t, k=1)
    if exif_orient == 3:
        return np.rot90(t, k=2)
    if exif_orient in (None, 0, 1):
        jw, jh = jpg_size
        jpg_portrait = jh > jw
        arr_portrait = t.shape[0] > t.shape[1]
        if jpg_portrait != arr_portrait:      # shapes disagree -> rotate to match
            return np.rot90(t, k=-1)
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--cache", required=True)
    a = ap.parse_args()
    import flirimageextractor
    fir = flirimageextractor.FlirImageExtractor()
    files = sorted(glob.glob(os.path.join(a.data, "**", "*.jpg"), recursive=True) +
                   glob.glob(os.path.join(a.data, "**", "*.JPG"), recursive=True))
    print("found %d jpg files" % len(files))
    failed, shown = [], False
    for n, p in enumerate(files, 1):
        cls = os.path.basename(os.path.dirname(p))
        name = os.path.splitext(os.path.basename(p))[0]
        out = os.path.join(a.cache, cls, name + ".npy")
        if os.path.exists(out):
            continue
        try:
            fir.process_image(p)
            t = fir.get_thermal_np()
            im = Image.open(p)
            t = fix_orientation(t, im.getexif().get(0x0112), im.size)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            np.save(out, np.ascontiguousarray(t).astype(np.float32))
        except Exception:
            failed.append(p)
            if not shown:
                traceback.print_exc(); shown = True
        if n % 100 == 0:
            print("  %d/%d" % (n, len(files)))
    if failed:
        with open(os.path.join(a.cache, "failed.txt"), "w") as f:
            f.write("\n".join(failed))
    print("done. failed: %d" % len(failed))


if __name__ == "__main__":
    main()
