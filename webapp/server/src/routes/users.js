import bcrypt from "bcryptjs";
import express from "express";
import db from "../db.js";
import { requireAuth } from "../middleware/auth.js";

const router = express.Router();
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

router.use(requireAuth);

router.put("/me", (req, res, next) => {
  try {
    const name = String(req.body?.name || "").trim();
    const email = String(req.body?.email || "").trim().toLowerCase();

    if (name.length < 2) {
      return res.status(400).json({ message: "Name must be at least 2 characters." });
    }
    if (!EMAIL_RE.test(email)) {
      return res.status(400).json({ message: "Please enter a valid email address." });
    }

    const conflict = db
      .prepare("SELECT id FROM users WHERE email = ? AND id != ?")
      .get(email, req.user.id);
    if (conflict) {
      return res.status(409).json({ message: "That email is already in use." });
    }

    db.prepare("UPDATE users SET name = ?, email = ? WHERE id = ?").run(name, email, req.user.id);
    const user = db
      .prepare("SELECT id, name, email, created_at FROM users WHERE id = ?")
      .get(req.user.id);
    res.json({ user });
  } catch (err) {
    next(err);
  }
});

router.put("/me/password", async (req, res, next) => {
  try {
    const currentPassword = String(req.body?.currentPassword || "");
    const newPassword = String(req.body?.newPassword || "");

    if (!currentPassword || newPassword.length < 6) {
      return res.status(400).json({
        message: "Current password and a new password of at least 6 characters are required.",
      });
    }

    const row = db.prepare("SELECT password_hash FROM users WHERE id = ?").get(req.user.id);
    if (!row || !(await bcrypt.compare(currentPassword, row.password_hash))) {
      return res.status(400).json({ message: "Current password is incorrect." });
    }

    const newHash = await bcrypt.hash(newPassword, 10);
    db.prepare("UPDATE users SET password_hash = ? WHERE id = ?").run(newHash, req.user.id);
    res.json({ message: "Password updated successfully." });
  } catch (err) {
    next(err);
  }
});

router.get("/me/stats", (req, res) => {
  const row = db
    .prepare(
      `SELECT
        COUNT(*) AS total_analyses,
        COALESCE(SUM(CASE WHEN rf_status = 'FAULT' THEN 1 ELSE 0 END), 0) AS rf_faults,
        COALESCE(SUM(CASE WHEN cnn_status = 'FAULT' THEN 1 ELSE 0 END), 0) AS cnn_faults,
        COALESCE(SUM(n_hotspots), 0) AS total_hotspots
      FROM analyses
      WHERE user_id = ?`
    )
    .get(req.user.id);
  res.json(row);
});

export default router;
