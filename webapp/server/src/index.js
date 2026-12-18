import path from "node:path";
import { fileURLToPath } from "node:url";
import cors from "cors";
import dotenv from "dotenv";
import express from "express";
import morgan from "morgan";
import multer from "multer";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.resolve(__dirname, "..", ".env") });

import "./db.js";
import analysesRouter from "./routes/analyses.js";
import authRouter from "./routes/auth.js";
import metricsRouter from "./routes/metrics.js";
import usersRouter from "./routes/users.js";

const app = express();
const PORT = Number(process.env.PORT || 5000);
const rawOrigins = process.env.CLIENT_ORIGIN || "http://localhost:5173";
const allowedOrigins = rawOrigins
  .split(",")
  .map((s) => s.trim().replace(/\/+$/, ""))
  .filter(Boolean);
const allowVercelPreviews = process.env.ALLOW_VERCEL_PREVIEWS === "true";
const rawMlUrl = (process.env.ML_URL || "http://127.0.0.1:8000").trim().replace(/\/+$/, "");
const ML_URL = /^https?:\/\//i.test(rawMlUrl) ? rawMlUrl : `http://${rawMlUrl}`;

app.use(
  cors({
    origin(origin, cb) {
      if (!origin) return cb(null, true);
      const clean = origin.replace(/\/+$/, "");
      if (allowedOrigins.includes("*") || allowedOrigins.includes(clean)) {
        return cb(null, true);
      }
      if (allowVercelPreviews && /^https:\/\/[a-z0-9-]+\.vercel\.app$/i.test(clean)) {
        return cb(null, true);
      }
      return cb(new Error("Not allowed by CORS"));
    },
    credentials: true,
  })
);
app.use(express.json({ limit: "1mb" }));
app.use(morgan("dev"));

app.get("/api/health", async (_req, res) => {
  let ml = "down";
  try {
    const r = await fetch(`${ML_URL}/health`, { signal: AbortSignal.timeout(15000) });
    if (r.ok) {
      ml = await r.json();
    }
  } catch {
    ml = "down";
  }
  res.json({ api: "ok", ml });
});

app.use("/api/auth", authRouter);
app.use("/api/users", usersRouter);
app.use("/api/analyses", analysesRouter);
app.use("/api/metrics", metricsRouter);

app.use((err, _req, res, _next) => {
  if (err instanceof multer.MulterError) {
    if (err.code === "LIMIT_FILE_SIZE") {
      return res.status(400).json({ message: "Uploaded file exceeds the 20 MB limit." });
    }
    return res.status(400).json({ message: err.message });
  }
  if (err?.message && err.message.includes("Only image files")) {
    return res.status(400).json({ message: err.message });
  }
  console.error(err);
  return res.status(500).json({ message: err?.message || "Internal server error." });
});

app.listen(PORT, () => {
  console.log(`API server listening on http://localhost:${PORT}`);
});
