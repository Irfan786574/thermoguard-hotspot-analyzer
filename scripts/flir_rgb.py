"""Read the embedded visible-light image from a FLIR JPG by calling exiftool directly
(flirimageextractor's own RGB path fails on this machine with FileNotFoundError)."""
import os, sys, glob, shutil, subprocess
import numpy as np, cv2


def find_exiftool():
    env = os.environ.get("EXIFTOOL")
    if env and os.path.exists(env):
        return env
    for base in {sys.prefix, os.path.join(sys.prefix, "Lib"), os.path.join(sys.prefix, "lib")}:
        hits = glob.glob(os.path.join(base, "**", "exiftool*.exe"), recursive=True)
        if hits:
            return hits[0]
    return shutil.which("exiftool") or shutil.which("exiftool.exe")


def get_rgb(path, exiftool=None):
    """Returns the visible image as a BGR uint8 array, or None if the file has none."""
    et = exiftool or find_exiftool()
    if not et:
        raise RuntimeError("exiftool not found (set env var EXIFTOOL to its full path)")
    r = subprocess.run([et, "-b", "-EmbeddedImage", path], capture_output=True, timeout=60)
    if len(r.stdout) < 2000:
        return None
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR)
