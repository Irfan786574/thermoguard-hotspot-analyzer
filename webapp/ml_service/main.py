"""FastAPI inference server for Thermal Hotspot Analyzer."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve, roc_curve

load_dotenv(Path(__file__).resolve().parent / ".env")

from pipeline import ModelBundle, ROOT, analyze_image  # noqa: E402

bundle = ModelBundle()
_metrics_cache: dict[str, Any] | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bundle.load()
    yield


app = FastAPI(title="Thermal Hotspot ML Service", version="1.0.0", lifespan=lifespan)


def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return df.where(pd.notnull(df), None).to_dict("records")


def _confusion_dict(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, int]:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}


def _downsample_roc(y_true: np.ndarray, scores: np.ndarray, max_pts: int = 100) -> list[dict[str, float]]:
    fpr, tpr, _ = roc_curve(y_true, scores)
    if len(fpr) > max_pts:
        idx = np.linspace(0, len(fpr) - 1, max_pts, dtype=int)
        fpr = fpr[idx]
        tpr = tpr[idx]
    return [{"fpr": round(float(f), 4), "tpr": round(float(t), 4)} for f, t in zip(fpr, tpr)]


def _downsample_pr(y_true: np.ndarray, scores: np.ndarray, max_pts: int = 100) -> list[dict[str, float]]:
    precision, recall, _ = precision_recall_curve(y_true, scores)
    order = np.argsort(recall)
    recall = recall[order]
    precision = precision[order]
    if len(recall) > max_pts:
        idx = np.linspace(0, len(recall) - 1, max_pts, dtype=int)
        recall = recall[idx]
        precision = precision[idx]
    return [{"recall": round(float(r), 4), "precision": round(float(p), 4)} for r, p in zip(recall, precision)]


def _build_metrics() -> dict[str, Any]:
    res_dir = ROOT / "results"
    cnn_comp = pd.read_csv(res_dir / "cnn" / "cnn_comparison.csv")
    model_comp = pd.read_csv(res_dir / "model" / "model_comparison.csv")
    oof = pd.read_csv(res_dir / "cnn" / "cnn_oof_predictions.csv")
    feats = pd.read_csv(res_dir / "hotspot_features.csv")[["uid", "dt"]]
    merged = oof.merge(feats, on="uid", how="left")

    y = merged["label"].astype(int).values
    p_rf = merged["p_rf"].astype(float).values
    p_cnn = merged["p_cnn"].astype(float).values
    dt_vals = merged["dt"].fillna(0.0).astype(float).values

    confusion = {
        "rule": _confusion_dict(y, (dt_vals >= 10.0).astype(int)),
        "random_forest": _confusion_dict(y, (p_rf >= 0.5).astype(int)),
        "resnet18": _confusion_dict(y, (p_cnn >= 0.5).astype(int)),
    }
    roc = {
        "random_forest": _downsample_roc(y, p_rf),
        "resnet18": _downsample_roc(y, p_cnn),
    }
    pr = {
        "random_forest": _downsample_pr(y, p_rf),
        "resnet18": _downsample_pr(y, p_cnn),
    }
    ap = {
        "rule": round(float(average_precision_score(y, dt_vals)), 3),
        "random_forest": round(float(average_precision_score(y, p_rf)), 3),
        "resnet18": round(float(average_precision_score(y, p_cnn)), 3),
    }
    sweep_path = res_dir / "table7_threshold_sweep.csv"
    threshold_sweep = _clean_records(pd.read_csv(sweep_path)) if sweep_path.is_file() else []

    table1 = _clean_records(pd.read_csv(res_dir / "table1_method_comparison.csv"))
    table2 = _clean_records(pd.read_csv(res_dir / "table2_class_stats.csv"))
    table4 = _clean_records(pd.read_csv(res_dir / "table4_severity_counts.csv"))

    pub_dir = ROOT / "data" / "public"
    class_counts: list[dict[str, Any]] = []
    if pub_dir.is_dir():
        for cls_dir in sorted(pub_dir.iterdir()):
            if cls_dir.is_dir():
                cnt = sum(1 for p in cls_dir.iterdir() if p.is_file())
                class_counts.append({"class": cls_dir.name, "images": cnt})

    return {
        "comparison": _clean_records(cnn_comp),
        "model_comparison": _clean_records(model_comp),
        "confusion": confusion,
        "roc": roc,
        "pr": pr,
        "ap": ap,
        "threshold_sweep": threshold_sweep,
        "table1": table1,
        "table2": table2,
        "table4": table4,
        "dataset_classes": class_counts,
        "n_labelled_hotspots": int(len(merged)),
        "n_labelled_faults": int(y.sum()),
    }


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok" if bundle.loaded else "loading",
        "models_loaded": bundle.loaded,
        "exiftool": bool(bundle.exiftool_path),
        "engine": bundle.engine,
        "torch_version": bundle.engine,
    }


@app.get("/metrics")
def get_metrics() -> dict[str, Any]:
    global _metrics_cache
    if _metrics_cache is None:
        _metrics_cache = _build_metrics()
    return _metrics_cache


@app.post("/analyze")
async def analyze_endpoint(
    thermal: UploadFile = File(...),
    optical: UploadFile | None = File(None),
    tmin: float | None = Form(None),
    tmax: float | None = Form(None),
    palette: str = Form("auto"),
) -> dict[str, Any]:
    thermal_bytes = await thermal.read()
    if not thermal_bytes:
        raise HTTPException(status_code=400, detail="Uploaded thermal file is empty.")

    optical_bytes = await optical.read() if optical is not None else None
    if optical_bytes is not None and len(optical_bytes) == 0:
        optical_bytes = None

    try:
        return analyze_image(
            bundle=bundle,
            thermal_bytes=thermal_bytes,
            filename=thermal.filename or "upload.jpg",
            optical_bytes=optical_bytes,
            tmin=tmin,
            tmax=tmax,
            palette=palette or "auto",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc
