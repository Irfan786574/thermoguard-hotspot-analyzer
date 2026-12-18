"""Palette LUTs and colour-to-temperature inversion for non-radiometric thermal images."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageOps


def _iron_lut() -> np.ndarray:
    """Build 256x3 RGB LUT matching classic FLIR Ironbow palette."""
    stops = [
        (0, (0, 0, 0)),
        (42, (30, 0, 120)),
        (95, (150, 0, 160)),
        (150, (230, 60, 40)),
        (205, (255, 170, 0)),
        (235, (255, 240, 120)),
        (255, (255, 255, 255)),
    ]
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    lut = np.zeros((256, 3), dtype=np.float32)
    grid = np.arange(256, dtype=np.float32)
    for ch in range(3):
        ys = np.array([s[1][ch] for s in stops], dtype=np.float32)
        lut[:, ch] = np.interp(grid, xs, ys)
    return lut


def _cv2_lut(code: int) -> np.ndarray:
    ramp = np.arange(256, dtype=np.uint8).reshape(256, 1)
    bgr = cv2.applyColorMap(ramp, code).reshape(256, 3)
    return bgr[:, ::-1].astype(np.float32)


def _gray_lut() -> np.ndarray:
    ramp = np.arange(256, dtype=np.float32)[:, None]
    return np.repeat(ramp, 3, axis=1)


PALETTES: dict[str, np.ndarray] = {
    "iron": _iron_lut(),
    "inferno": _cv2_lut(cv2.COLORMAP_INFERNO),
    "magma": _cv2_lut(cv2.COLORMAP_MAGMA),
    "plasma": _cv2_lut(cv2.COLORMAP_PLASMA),
    "jet": _cv2_lut(cv2.COLORMAP_JET),
    "rainbow": _cv2_lut(cv2.COLORMAP_RAINBOW),
    "hot": _cv2_lut(cv2.COLORMAP_HOT),
    "gray": _gray_lut(),
}

PALETTE_NAMES = ["auto", *PALETTES.keys()]


def _nearest_palette_map(rgb_flat: np.ndarray, lut: np.ndarray, chunk: int = 16384) -> tuple[np.ndarray, np.ndarray, float]:
    """Return (nearest_index, min_l2_rgb_dist, mean_dist) for float32 N x 3 pixels."""
    n = rgb_flat.shape[0]
    idx_out = np.empty(n, dtype=np.int32)
    dist_out = np.empty(n, dtype=np.float32)
    lut_sq = np.sum(lut * lut, axis=1)[None, :]  # (1, 256)
    for start in range(0, n, chunk):
        end = min(start + chunk, n)
        pts = rgb_flat[start:end]
        pts_sq = np.sum(pts * pts, axis=1, keepdims=True)
        d2 = np.maximum(pts_sq + lut_sq - 2.0 * (pts @ lut.T), 0.0)
        best = np.argmin(d2, axis=1)
        idx_out[start:end] = best
        dist_out[start:end] = np.sqrt(d2[np.arange(end - start), best])
    return idx_out, dist_out, float(np.mean(dist_out))


def _resize_to_long_side(arr: np.ndarray, target_long: int, interp: int) -> np.ndarray:
    h, w = arr.shape[:2]
    long_side = max(h, w)
    if long_side == 0:
        return arr
    scale = target_long / float(long_side)
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    return cv2.resize(arr, (nw, nh), interpolation=interp)


def estimate_temperature_from_image(
    im: Image.Image,
    tmin: float = 15.0,
    tmax: float = 45.0,
    palette: str = "auto",
    dist_threshold: float = 40.0,
) -> tuple[np.ndarray, dict]:
    """Invert a colour-mapped thermal image into an approximate float32 temperature array."""
    im_rgb = ImageOps.exif_transpose(im).convert("RGB")
    arr_rgb = np.asarray(im_rgb, dtype=np.uint8)

    # Downsample to <= 320px long side with NEAREST to keep pure palette colours
    h0, w0 = arr_rgb.shape[:2]
    if max(h0, w0) > 320:
        small = _resize_to_long_side(arr_rgb, 320, cv2.INTER_NEAREST)
    else:
        small = arr_rgb

    flat = small.reshape(-1, 3).astype(np.float32)

    chosen = (palette or "auto").lower()
    if chosen != "auto" and chosen in PALETTES:
        idx, dist, mean_dist = _nearest_palette_map(flat, PALETTES[chosen])
    else:
        best_name = "iron"
        best_res = None
        best_mean = float("inf")
        # Evaluate on a strided sample first for speed if very large, though <=320x320 is at most 102k px
        sample = flat[::2] if len(flat) > 30000 else flat
        for name, lut in PALETTES.items():
            _, _, m_dist = _nearest_palette_map(sample, lut)
            if m_dist < best_mean:
                best_mean = m_dist
                best_name = name
        chosen = best_name
        idx, dist, mean_dist = _nearest_palette_map(flat, PALETTES[chosen])
        best_res = (idx, dist, mean_dist)
        idx, dist, mean_dist = best_res

    norm_val = (idx.astype(np.float32) / 255.0).reshape(small.shape[:2])
    invalid_mask = (dist > dist_threshold).reshape(small.shape[:2])

    temps_small = (tmin + norm_val * (tmax - tmin)).astype(np.float32)
    # Neutral fill in invalid spots before area resize so they don't bleed wildly
    valid_vals = temps_small[~invalid_mask]
    fill_val = float(np.median(valid_vals)) if valid_vals.size else float((tmin + tmax) * 0.5)
    temps_clean = np.where(invalid_mask, fill_val, temps_small).astype(np.float32)

    # Resize to 160px long side (matching FLIR Lepton/160x120 scale expected by detect.py)
    temps_out = _resize_to_long_side(temps_clean, 160, cv2.INTER_AREA).astype(np.float32)
    invalid_out = _resize_to_long_side(invalid_mask.astype(np.uint8), 160, cv2.INTER_NEAREST).astype(bool)

    # Only mark invalid if enough valid pixels remain (>30%) so optical images still produce a viewable array
    valid_ratio = float(np.mean(~invalid_out))
    if valid_ratio > 0.30:
        temps_out[invalid_out] = -20.0

    thermal_like = mean_dist <= 35.0
    return temps_out, {
        "palette": chosen,
        "mean_palette_distance": round(mean_dist, 2),
        "valid_ratio": round(valid_ratio, 3),
        "thermal_like": bool(thermal_like),
        "tmin": float(tmin),
        "tmax": float(tmax),
    }
