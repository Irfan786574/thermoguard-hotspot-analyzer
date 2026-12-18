# ThermoGuard — Substation Thermal Hotspot Analyzer

Web-based thermal hotspot diagnostic platform powered by **Random Forest** (13 geometric & thermal features) and **ResNet18** (transfer learning on 112×112 thermal crops), alongside a rule-based ΔT baseline.

## Features
- **Authentication & User Profiles**: JWT + bcrypt signup/login, profile management, password updates, and per-user SQLite analysis history.
- **Radiometric & Non-Radiometric Support**: Extracts exact °C arrays from FLIR radiometric JPGs (`flirimageextractor` / `flyr`) and falls back to colour-palette temperature estimation for PNG/JPG exports.
- **Dual-Model Diagnostics**: Side-by-side Random Forest and ResNet18 verdicts, interactive thermal viewer with colormap switching, pixel temperature crosshair, clickable bounding boxes, and PDF/CSV report export.
- **Validation Dashboard**: 5-fold GroupKFold accuracy/precision/recall/F1/AUC comparison, ROC curves, confusion matrices, and dataset severity statistics.

## Local Development

From `webapp/`:

```powershell
npm install
npm run install:all
npm run dev
```

- Frontend (React + Vite + Tailwind v4): `http://localhost:5173`
- Node/Express API: `http://localhost:5000`
- Python FastAPI ML Service: `http://127.0.0.1:8000`

See [webapp/README.md](webapp/README.md) for Python package installation details.

## Deployment

### 1. Frontend on Vercel
Import this repository into **Vercel**:
- Root `vercel.json` is pre-configured to build `webapp/client` (`dist/`) with SPA rewrites. (You may also set Root Directory to `webapp/client`.)
- Set environment variable **`VITE_API_URL`** to your deployed Node API URL (e.g., `https://thermoguard-api.onrender.com`).

### 2. Backend + ML Service (Render / Railway / Docker)
Because the Python ML service uses PyTorch and ResNet18 weights (~43 MB), host the backend services via Docker:
- **Render Blueprint**: Connect this repo as a Blueprint using `render.yaml` (`thermoguard-ml` via `Dockerfile.ml` and `thermoguard-api` via `webapp/server/Dockerfile`).
- **Docker Compose**:
  ```bash
  docker compose up --build -d
  ```
- Set `CLIENT_ORIGIN` on the Node API service to your Vercel URL (comma-separated for multiple origins).
