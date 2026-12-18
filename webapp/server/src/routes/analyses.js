import path from "node:path";
import express from "express";
import multer from "multer";
import db from "../db.js";
import { requireAuth } from "../middleware/auth.js";

const router = express.Router();
const ALLOWED_EXTS = new Set([".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"]);

const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 20 * 1024 * 1024 },
  fileFilter: (_req, file, cb) => {
    const ext = path.extname(file.originalname || "").toLowerCase();
    const isImageMime = (file.mimetype || "").startsWith("image/");
    if (isImageMime || ALLOWED_EXTS.has(ext)) {
      return cb(null, true);
    }
    cb(new Error("Only image files (JPG, PNG, BMP, TIFF, WEBP) are supported."));
  },
});

router.use(requireAuth);

router.post(
  "/",
  upload.fields([
    { name: "thermal", maxCount: 1 },
    { name: "optical", maxCount: 1 },
  ]),
  async (req, res, next) => {
    try {
      const thermalFile = req.files?.thermal?.[0];
      if (!thermalFile) {
        return res.status(400).json({ message: "Please select a thermal image to analyze." });
      }
      const opticalFile = req.files?.optical?.[0];

      const form = new FormData();
      form.append(
        "thermal",
        new Blob([thermalFile.buffer], { type: thermalFile.mimetype || "application/octet-stream" }),
        thermalFile.originalname || "thermal.jpg"
      );
      if (opticalFile) {
        form.append(
          "optical",
          new Blob([opticalFile.buffer], { type: opticalFile.mimetype || "application/octet-stream" }),
          opticalFile.originalname || "optical.jpg"
        );
      }
      if (req.body?.tmin !== undefined && req.body.tmin !== "") {
        form.append("tmin", String(req.body.tmin));
      }
      if (req.body?.tmax !== undefined && req.body.tmax !== "") {
        form.append("tmax", String(req.body.tmax));
      }
      if (req.body?.palette) {
        form.append("palette", String(req.body.palette));
      }

      const rawMlUrl = (process.env.ML_URL || "http://127.0.0.1:8000").trim().replace(/\/+$/, "");
      const mlUrl = /^https?:\/\//i.test(rawMlUrl) ? rawMlUrl : `http://${rawMlUrl}`;
      let mlRes;
      try {
        mlRes = await fetch(`${mlUrl}/analyze`, { method: "POST", body: form });
      } catch {
        return res.status(503).json({
          message: "ML inference service is unavailable. Ensure the Python ML service is running.",
        });
      }

      const payload = await mlRes.json().catch(() => ({}));
      if (!mlRes.ok) {
        return res.status(mlRes.status).json({
          message: payload.detail || "ML inference failed.",
        });
      }

      const filename = thermalFile.originalname || payload.filename || "image";
      const mode = payload.mode || "radiometric";
      const rfStatus = payload.verdicts?.random_forest?.status || "OK";
      const cnnStatus = payload.verdicts?.resnet18?.status || "OK";
      const ruleSeverity = payload.verdicts?.rule?.severity || "NONE";
      const nHotspots = Number(payload.n_hotspots || 0);
      const maxDt = Number(payload.verdicts?.rule?.max_dt || 0);

      const info = db
        .prepare(
          `INSERT INTO analyses
           (user_id, filename, mode, rf_status, cnn_status, rule_severity, n_hotspots, max_dt, result_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`
        )
        .run(
          req.user.id,
          filename,
          mode,
          rfStatus,
          cnnStatus,
          ruleSeverity,
          nHotspots,
          maxDt,
          JSON.stringify(payload)
        );

      const row = db
        .prepare(
          `SELECT id, filename, mode, rf_status, cnn_status, rule_severity, n_hotspots, max_dt, created_at
           FROM analyses WHERE id = ?`
        )
        .get(info.lastInsertRowid);

      return res.status(201).json({ ...row, result: payload });
    } catch (err) {
      next(err);
    }
  }
);

router.get("/", (req, res) => {
  const limit = Math.min(Math.max(Number(req.query.limit) || 20, 1), 100);
  const rows = db
    .prepare(
      `SELECT id, filename, mode, rf_status, cnn_status, rule_severity, n_hotspots, max_dt, created_at
       FROM analyses
       WHERE user_id = ?
       ORDER BY datetime(created_at) DESC, id DESC
       LIMIT ?`
    )
    .all(req.user.id, limit);
  res.json({ analyses: rows });
});

router.get("/:id", (req, res) => {
  const row = db
    .prepare("SELECT * FROM analyses WHERE id = ? AND user_id = ?")
    .get(Number(req.params.id), req.user.id);
  if (!row) {
    return res.status(404).json({ message: "Analysis not found." });
  }
  res.json({
    id: row.id,
    filename: row.filename,
    mode: row.mode,
    rf_status: row.rf_status,
    cnn_status: row.cnn_status,
    rule_severity: row.rule_severity,
    n_hotspots: row.n_hotspots,
    max_dt: row.max_dt,
    created_at: row.created_at,
    result: JSON.parse(row.result_json),
  });
});

router.delete("/:id", (req, res) => {
  const info = db
    .prepare("DELETE FROM analyses WHERE id = ? AND user_id = ?")
    .run(Number(req.params.id), req.user.id);
  if (info.changes === 0) {
    return res.status(404).json({ message: "Analysis not found." });
  }
  res.json({ message: "Analysis deleted." });
});

export default router;
