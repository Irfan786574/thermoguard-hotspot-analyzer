"""Inference pipeline reusing the project's scripts/detect.py, predict.py, train_cnn.py, extract_temps_v2.py."""
from __future__ import annotations

import base64
import io
import os
import sys
import tempfile
import time
import warnings
from pathlib import Path
from typing import Any

import cv2
try:
    import flirimageextractor
except Exception:
    flirimageextractor = None  # type: ignore[assignment]
import flyr
import joblib
import numpy as np
from PIL import Image, ImageOps
from sklearn.exceptions import InconsistentVersionWarning

from palettes import estimate_temperature_from_image

ROOT = Path(os.getenv("PROJECT_ROOT") or Path(__file__).resolve().parents[2])
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import detect as D  # noqa: E402
import extract_temps_v2 as E  # noqa: E402
import extract_visible as EV  # noqa: E402
import features_rgb as FRGB  # noqa: E402
import flir_rgb as FLIRRGB  # noqa: E402
import predict as P  # noqa: E402

RF_MODEL_PATH = ROOT / "results" / "model" / "rf_model.joblib"
CNN_MODEL_PATH = ROOT / "results" / "cnn" / "resnet18_hotspot.pt"
CNN_ONNX_PATH = ROOT / "results" / "cnn" / "resnet18_hotspot.onnx"

MIN_VALID_CROP = -10.0
CROP_MARGIN = 12
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

JPEG_EXTS = {".jpg", ".jpeg", ".jpe"}


def make_crop(t: np.ndarray, r: dict[str, Any], size: int = 112) -> np.ndarray:
    """Same view as train_cnn.py: inferno colours, whole-image scale, white box, padded to square."""
    H, W = t.shape
    x0, y0 = max(r["x"] - CROP_MARGIN, 0), max(r["y"] - CROP_MARGIN, 0)
    x1, y1 = min(r["x"] + r["w"] + CROP_MARGIN, W), min(r["y"] + r["h"] + CROP_MARGIN, H)
    v = t[t > MIN_VALID_CROP]
    lo = float(np.percentile(v, 1)) if v.size else float(t.min())
    hi = float(t.max())
    g = np.clip((t[y0:y1, x0:x1] - lo) / max(hi - lo, 1e-6), 0, 1)
    im = cv2.applyColorMap((g * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    cv2.rectangle(im, (r["x"] - x0, r["y"] - y0), (r["x"] - x0 + r["w"] - 1, r["y"] - y0 + r["h"] - 1), (255, 255, 255), 1)
    s = max(im.shape[:2])
    canvas = np.zeros((s, s, 3), np.uint8)
    canvas[:im.shape[0], :im.shape[1]] = im
    canvas = cv2.resize(canvas, (size, size), interpolation=cv2.INTER_NEAREST)
    return cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)


def _predict_cnn_onnx(session: Any, crops_rgb: np.ndarray) -> list[float]:
    x = crops_rgb.astype(np.float32) / 255.0
    x = (x - IMAGENET_MEAN) / IMAGENET_STD
    x = np.ascontiguousarray(np.transpose(x, (0, 3, 1, 2)), dtype=np.float32)
    logits = session.run(None, {"input": x})[0]
    logits = logits - np.max(logits, axis=1, keepdims=True)
    exp = np.exp(logits)
    probs = exp / np.sum(exp, axis=1, keepdims=True)
    return probs[:, 1].astype(float).tolist()


def _encode_png_b64(rgb_or_bgr: np.ndarray, is_bgr: bool = False) -> str:
    bgr = rgb_or_bgr if is_bgr else cv2.cvtColor(rgb_or_bgr, cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(".png", bgr)
    if not ok:
        raise RuntimeError("Failed to encode PNG image")
    return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def _pil_to_jpeg_b64(im: Image.Image, max_side: int = 800) -> str:
    im = ImageOps.exif_transpose(im).convert("RGB")
    w, h = im.size
    if max(w, h) > max_side:
        scale = max_side / float(max(w, h))
        im = im.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def _detect_exiftool() -> str | None:
    env_path = (os.getenv("EXIFTOOL_PATH") or "").strip()
    if env_path and Path(env_path).is_file():
        return env_path
    import shutil

    found = shutil.which("exiftool")
    if found:
        return found
    for candidate in (
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ExifTool" / "ExifTool.exe",
        Path(r"C:\Program Files\ExifTool\ExifTool.exe"),
    ):
        if candidate.is_file():
            return str(candidate)
    return None


class ModelBundle:
    def __init__(self) -> None:
        self.rf_bundle: dict[str, Any] | None = None
        self.resnet: Any = None
        self.ort_session: Any = None
        self.engine: str = "unloaded"
        self.exiftool_path: str | None = None
        self.loaded = False

    def load(self) -> None:
        self.exiftool_path = _detect_exiftool()
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=InconsistentVersionWarning)
            self.rf_bundle = joblib.load(RF_MODEL_PATH)

        if CNN_ONNX_PATH.is_file():
            try:
                import onnxruntime as ort

                opts = ort.SessionOptions()
                opts.intra_op_num_threads = 1
                opts.inter_op_num_threads = 1
                self.ort_session = ort.InferenceSession(
                    str(CNN_ONNX_PATH),
                    sess_options=opts,
                    providers=["CPUExecutionProvider"],
                )
                self.engine = f"onnxruntime {ort.__version__}"
                self.loaded = True
                return
            except Exception:
                self.ort_session = None

        import torch
        import train_cnn as C

        model = C.new_model(pretrained=False)
        state = torch.load(CNN_MODEL_PATH, map_location="cpu", weights_only=True)
        model.load_state_dict(state)
        model.eval()
        self.resnet = model
        self.engine = f"torch {torch.__version__}"
        self.loaded = True


def _encode_jpeg_b64(bgr: np.ndarray, quality: int = 88) -> str:
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise RuntimeError("Failed to encode JPEG image")
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def _extract_embedded_rgb(
    flir_extractor: Any,
    tmp_path: str,
    exiftool_path: str | None,
    thermal_shape: tuple[int, int],
) -> np.ndarray | None:
    raw_bgr: np.ndarray | None = None
    # 1. Try teammate's direct exiftool -b -EmbeddedImage reader
    if exiftool_path:
        try:
            raw_bgr = FLIRRGB.get_rgb(tmp_path, exiftool=exiftool_path)
        except Exception:
            raw_bgr = None
    # 2. Try flirimageextractor embedded RGB
    if (raw_bgr is None or raw_bgr.size == 0) and flir_extractor is not None:
        try:
            rgb = flir_extractor.get_rgb_np()
            if rgb is not None and rgb.size > 0:
                raw_bgr = cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2BGR)
        except Exception:
            raw_bgr = None
    # 3. Try pure-Python flyr embedded optical photo
    if raw_bgr is None or raw_bgr.size == 0:
        try:
            unpacked = flyr.unpack(tmp_path)
            optical = getattr(unpacked, "optical", None)
            if optical is not None:
                if isinstance(optical, Image.Image):
                    raw_bgr = cv2.cvtColor(np.asarray(optical.convert("RGB"), dtype=np.uint8), cv2.COLOR_RGB2BGR)
                elif isinstance(optical, np.ndarray) and optical.size > 0:
                    raw_bgr = cv2.cvtColor(optical.astype(np.uint8), cv2.COLOR_RGB2BGR)
        except Exception:
            raw_bgr = None

    if raw_bgr is None or raw_bgr.size == 0:
        return None

    bgr = EV.match_orientation(raw_bgr, thermal_shape)
    bgr = EV.crop_to_thermal_fov(bgr, thermal_shape, 0.8, 0.0, 0.0)
    bgr = cv2.resize(bgr, (thermal_shape[1] * 4, thermal_shape[0] * 4), interpolation=cv2.INTER_CUBIC)
    return bgr


def load_temperature(
    file_bytes: bytes,
    filename: str,
    exiftool_path: str | None = None,
    tmin: float | None = None,
    tmax: float | None = None,
    palette: str = "auto",
) -> tuple[np.ndarray, str, dict[str, Any]]:
    """Extract raw float32 temperature array from radiometric FLIR JPG or fall back to palette inversion."""
    try:
        im = Image.open(io.BytesIO(file_bytes))
        im.load()
    except Exception as exc:
        raise ValueError(f"Unreadable image file: {exc}") from exc

    exif_orient = im.getexif().get(0x0112)
    jpg_size = im.size
    original_preview = _pil_to_jpeg_b64(im)

    ext = Path(filename or "upload.jpg").suffix.lower()
    is_jpeg = ext in JPEG_EXTS or (im.format or "").upper() == "JPEG"

    warnings_list: list[str] = []
    embedded_optical: str | None = None
    fallback_reason: str | None = None

    if is_jpeg:
        tmp_fd, tmp_path = tempfile.mkstemp(suffix=".jpg")
        try:
            os.close(tmp_fd)
            with open(tmp_path, "wb") as fh:
                fh.write(file_bytes)

            # 1. Try flirimageextractor + exiftool (matches extract_temps_v2.py)
            if exiftool_path and flirimageextractor is not None:
                try:
                    fir = flirimageextractor.FlirImageExtractor(exiftool_path=exiftool_path)
                    fir.process_image(tmp_path)
                    t_raw = fir.get_thermal_np()
                    t_raw = E.fix_orientation(t_raw, exif_orient, jpg_size)
                    t_raw = np.ascontiguousarray(t_raw).astype(np.float32)
                    embedded_bgr = _extract_embedded_rgb(fir, tmp_path, exiftool_path, t_raw.shape)
                    return t_raw, "radiometric", {
                        "reader": "flirimageextractor",
                        "fallback_reason": None,
                        "palette": "radiometric",
                        "thermal_like": True,
                        "warnings": warnings_list,
                        "original_preview": original_preview,
                        "embedded_optical_bgr": embedded_bgr,
                    }
                except Exception as exc:
                    fallback_reason = f"flirimageextractor failed: {exc}"
            else:
                fallback_reason = "ExifTool binary not found"

            # 2. Try pure-Python flyr fallback
            try:
                unpacked = flyr.unpack(tmp_path)
                t_raw = unpacked.celsius
                t_raw = E.fix_orientation(t_raw, exif_orient, jpg_size)
                t_raw = np.ascontiguousarray(t_raw).astype(np.float32)
                embedded_bgr = _extract_embedded_rgb(None, tmp_path, exiftool_path, t_raw.shape)
                return t_raw, "radiometric", {
                    "reader": "flyr",
                    "fallback_reason": fallback_reason,
                    "palette": "radiometric",
                    "thermal_like": True,
                    "warnings": warnings_list,
                    "original_preview": original_preview,
                    "embedded_optical_bgr": embedded_bgr,
                }
            except Exception as exc:
                flyr_err = f"flyr failed: {exc}"
                fallback_reason = f"{fallback_reason}; {flyr_err}" if fallback_reason else flyr_err
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    # 3. Non-radiometric fallback: colour palette inversion
    used_tmin = 15.0 if tmin is None else float(tmin)
    used_tmax = 45.0 if tmax is None else float(tmax)
    if used_tmax <= used_tmin:
        used_tmax = used_tmin + 1.0

    t_est, pal_info = estimate_temperature_from_image(
        im,
        tmin=used_tmin,
        tmax=used_tmax,
        palette=palette or "auto",
    )

    if not pal_info["thermal_like"]:
        warnings_list.append(
            "This looks like a normal (optical) photo, not a thermal image — results are unreliable."
        )
    warnings_list.append(
        f"No radiometric data: temperatures estimated from colours using range "
        f"{used_tmin:.1f}–{used_tmax:.1f} °C ({pal_info['palette']} palette). "
        f"RandomForest uses absolute temperatures and is less reliable here; ResNet18 uses relative colours."
    )

    return t_est, "pseudo", {
        "reader": "palette_inversion",
        "fallback_reason": fallback_reason,
        "palette": pal_info["palette"],
        "mean_palette_distance": pal_info["mean_palette_distance"],
        "thermal_like": pal_info["thermal_like"],
        "warnings": warnings_list,
        "original_preview": original_preview,
        "embedded_optical_bgr": None,
        "estimated_range": [used_tmin, used_tmax],
    }


def _render_inferno_thermal_png(t: np.ndarray, scale: int = 4) -> str:
    """Inferno colorization matching detect.py annotate() without boxes or text."""
    v = t[t > D.MIN_VALID_TEMP]
    lo = float(np.percentile(v, 1)) if v.size else float(t.min())
    hi = float(t.max())
    norm = np.clip((t - lo) / max(hi - lo, 1e-6), 0, 1)
    bgr = cv2.applyColorMap((norm * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return _encode_png_b64(bgr, is_bgr=True)


def analyze_image(
    bundle: ModelBundle,
    thermal_bytes: bytes,
    filename: str,
    optical_bytes: bytes | None = None,
    tmin: float | None = None,
    tmax: float | None = None,
    palette: str = "auto",
) -> dict[str, Any]:
    if not bundle.loaded or bundle.rf_bundle is None or (bundle.ort_session is None and bundle.resnet is None):
        raise RuntimeError("Models are not loaded")

    t_start = time.perf_counter()
    raw, mode, info = load_temperature(
        thermal_bytes,
        filename,
        exiftool_path=bundle.exiftool_path,
        tmin=tmin,
        tmax=tmax,
        palette=palette,
    )
    t_load = time.perf_counter()

    # Reuse predict.verdict directly for RF predictions & hotspot detection
    rf_status, out = P.verdict(raw, bundle.rf_bundle, thr=0.5)
    t_rf = time.perf_counter()

    t = D.preprocess(raw)
    ref = D.reference(t)
    H, W = t.shape

    # Prepare aligned visible-light (RGB) BGR image for overlay & reflection features
    aligned_bgr: np.ndarray | None = None
    optical_b64: str | None = None
    optical_aligned = False
    overlay_b64: str | None = None

    if optical_bytes:
        try:
            opt_im = ImageOps.exif_transpose(Image.open(io.BytesIO(optical_bytes))).convert("RGB")
            opt_w, opt_h = opt_im.size
            opt_aspect = opt_w / max(opt_h, 1)
            th_aspect = W / max(H, 1)
            optical_aligned = abs(opt_aspect - th_aspect) / max(th_aspect, 1e-6) <= 0.10
            optical_b64 = _pil_to_jpeg_b64(opt_im)
            opt_bgr = cv2.cvtColor(np.asarray(opt_im, dtype=np.uint8), cv2.COLOR_RGB2BGR)
            resized_bgr = cv2.resize(opt_bgr, (W * 4, H * 4), interpolation=cv2.INTER_CUBIC)
            overlay_b64 = _encode_jpeg_b64(EV.overlay(t, resized_bgr))
            if optical_aligned:
                aligned_bgr = resized_bgr
        except Exception:
            pass

    if optical_b64 is None and info.get("embedded_optical_bgr") is not None:
        emb_bgr = info["embedded_optical_bgr"]
        if emb_bgr.shape[0] != H * 4 or emb_bgr.shape[1] != W * 4:
            emb_bgr = cv2.resize(emb_bgr, (W * 4, H * 4), interpolation=cv2.INTER_CUBIC)
        aligned_bgr = emb_bgr
        optical_aligned = True
        optical_b64 = _encode_jpeg_b64(emb_bgr)
        overlay_b64 = _encode_jpeg_b64(EV.overlay(t, emb_bgr))

    # CNN crops MUST come from raw array (matches train_cnn.py which loads raw cache)
    hotspots_raw = [h for _, h in out]
    if hotspots_raw:
        crops = [make_crop(raw, h, 112) for h in hotspots_raw]
        crops_arr = np.stack(crops)
        if bundle.ort_session is not None:
            cnn_probs = _predict_cnn_onnx(bundle.ort_session, crops_arr)
        else:
            import train_cnn as C

            cnn_probs = C.predict(bundle.resnet, crops_arr, "cpu").tolist()
    else:
        crops = []
        cnn_probs = []
    t_cnn = time.perf_counter()

    items: list[dict[str, Any]] = []
    for (p_rf, h), p_cnn, crop_rgb in zip(out, cnn_probs, crops):
        crop_big = cv2.resize(crop_rgb, (224, 224), interpolation=cv2.INTER_NEAREST)
        vis_feats = None
        if aligned_bgr is not None:
            vf = FRGB.feats(aligned_bgr, (H, W), h)
            vis_feats = {
                "v_ok": int(vf[0]),
                "v_bright": round(float(vf[1]), 3),
                "v_spec": round(float(vf[2]), 4),
                "v_spec_ctx": round(float(vf[3]), 4),
                "v_tex": round(float(vf[4]), 2),
                "v_edge": round(float(vf[5]), 4),
                "v_sat": round(float(vf[6]), 3),
                "reflection_risk": bool(vf[0] == 1 and (vf[2] >= 0.08 or vf[3] >= 0.15)),
            }
        items.append(
            {
                "id": 0,
                "x": int(h["x"]),
                "y": int(h["y"]),
                "w": int(h["w"]),
                "h": int(h["h"]),
                "area": int(h["area"]),
                "fill": round(float(h["fill"]), 3),
                "aspect": round(float(h["w"]) / max(int(h["h"]), 1), 3),
                "cx_rel": round((h["x"] + h["w"] / 2) / W, 3),
                "cy_rel": round((h["y"] + h["h"] / 2) / H, 3),
                "tmax": round(float(h["tmax"]), 2),
                "tmean": round(float(h["tmean"]), 2),
                "ring": round(float(h["ring"]), 2),
                "dt": round(float(h["dt"]), 2),
                "snr": round(float(h["snr"]), 2),
                "severity": h["sev"],
                "rf_prob": round(float(p_rf), 4),
                "cnn_prob": round(float(p_cnn), 4),
                "rf_label": "fault" if p_rf >= 0.5 else "harmless",
                "cnn_label": "fault" if p_cnn >= 0.5 else "harmless",
                "crop_png": _encode_png_b64(crop_big, is_bgr=False),
                "visible_features": vis_feats,
            }
        )

    items.sort(key=lambda z: max(z["rf_prob"], z["cnn_prob"]), reverse=True)
    for idx, item in enumerate(items, 1):
        item["id"] = idx

    max_rf = max((x["rf_prob"] for x in items), default=0.0)
    max_cnn = max((x["cnn_prob"] for x in items), default=0.0)
    max_dt = max((x["dt"] for x in items), default=0.0)
    rf_faults = sum(1 for x in items if x["rf_prob"] >= 0.5)
    cnn_faults = sum(1 for x in items if x["cnn_prob"] >= 0.5)
    cnn_status = "FAULT" if items and max_cnn >= 0.5 else "OK"

    sev_rank = {"NONE": 0, "OK": 1, "MINOR": 2, "MODERATE": 3, "CRITICAL": 4}
    worst_sev = max((x["severity"] for x in items), key=lambda s: sev_rank.get(s, 0), default="NONE")
    rule_status = "FAULT" if items and max_dt >= 10.0 else "OK"

    valid = t[t > D.MIN_VALID_TEMP]
    img_min = float(valid.min()) if valid.size else float(t.min())
    img_max = float(t.max())
    img_std = float(t.std())

    thermal_png = _render_inferno_thermal_png(t, scale=4)
    temps_rounded = np.round(t, 1).tolist()
    t_end = time.perf_counter()

    return {
        "filename": filename,
        "mode": mode,
        "reader": info["reader"],
        "reader_note": info.get("fallback_reason"),
        "palette": info["palette"],
        "thermal_like": info["thermal_like"],
        "warnings": info["warnings"],
        "verdicts": {
            "random_forest": {
                "status": rf_status,
                "max_prob": round(max_rf, 4),
                "n_fault": rf_faults,
            },
            "resnet18": {
                "status": cnn_status,
                "max_prob": round(max_cnn, 4),
                "n_fault": cnn_faults,
            },
            "rule": {
                "status": rule_status,
                "severity": worst_sev,
                "max_dt": round(max_dt, 2),
            },
            "agreement": rf_status == cnn_status,
        },
        "hotspots": items,
        "n_hotspots": len(items),
        "images": {
            "thermal_png": thermal_png,
            "original_preview": info["original_preview"],
            "optical_png": optical_b64,
            "overlay_png": overlay_b64,
            "optical_aligned": optical_aligned,
        },
        "temps": {
            "width": int(W),
            "height": int(H),
            "ref": round(float(ref), 2),
            "img_min": round(img_min, 2),
            "img_max": round(img_max, 2),
            "img_std": round(img_std, 2),
            "grid": temps_rounded,
        },
        "timings_ms": {
            "load": round((t_load - t_start) * 1000, 1),
            "rf": round((t_rf - t_load) * 1000, 1),
            "resnet18": round((t_cnn - t_rf) * 1000, 1),
            "total": round((t_end - t_start) * 1000, 1),
        },
    }
