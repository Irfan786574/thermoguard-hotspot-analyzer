import express from "express";
import { requireAuth } from "../middleware/auth.js";

const router = express.Router();
let cache = { data: null, expiresAt: 0 };

router.get("/", requireAuth, async (_req, res) => {
  if (cache.data && Date.now() < cache.expiresAt) {
    return res.json(cache.data);
  }
  const rawMlUrl = (process.env.ML_URL || "http://127.0.0.1:8000").trim().replace(/\/+$/, "");
  const mlUrl = /^https?:\/\//i.test(rawMlUrl) ? rawMlUrl : `http://${rawMlUrl}`;
  try {
    const mlRes = await fetch(`${mlUrl}/metrics`);
    if (!mlRes.ok) {
      return res.status(502).json({ message: "Unable to load metrics from ML service." });
    }
    const data = await mlRes.json();
    cache = { data, expiresAt: Date.now() + 5 * 60 * 1000 };
    res.json(data);
  } catch {
    res.status(503).json({ message: "ML inference service is unavailable." });
  }
});

export default router;
