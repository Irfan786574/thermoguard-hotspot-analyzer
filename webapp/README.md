# ThermoGuard — Substation Thermal Hotspot Web GUI

Web interface for the substation thermal hotspot project combining **Random Forest** (13 geometric/thermal features) and **ResNet18** (112px inferno crop transfer learning) with radiometric FLIR temperature extraction and non-radiometric colour-palette fallback.

## Architecture

- `ml_service/` — Python FastAPI inference service (`127.0.0.1:8000`) reusing `scripts/detect.py`, `scripts/predict.py`, `scripts/train_cnn.py`, and `scripts/extract_temps_v2.py`.
- `server/` — Node/Express API (`localhost:5000`) handling signup/login (JWT + bcrypt), user profile, SQLite (`node:sqlite`) storage, and ML proxy.
- `client/` — React + Vite + Tailwind CSS v4 frontend (`localhost:5173`).

## Prerequisites

- **Node.js 22+** (built-in `node:sqlite`)
- **Python 3.11+**
- **ExifTool** (optional; `flyr` is included as a pure-Python fallback for FLIR radiometric JPGs)

## Setup

1. Install Python ML dependencies (CPU PyTorch + service packages):
   ```powershell
   python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
   python -m pip install -r ml_service/requirements.txt
   ```
2. Configure environment files if needed:
   - `ml_service/.env` (copy from `ml_service/.env.example`, set `EXIFTOOL_PATH` if not on PATH)
   - `server/.env` (copy from `server/.env.example`, set a strong `JWT_SECRET`)
3. Install Node dependencies from `webapp/`:
   ```powershell
   npm install
   npm run install:all
   ```

## Running the App

From `webapp/`:

```powershell
npm run dev
```

This starts:
- Python ML service at `http://127.0.0.1:8000`
- Express API at `http://localhost:5000`
- Vite React UI at `http://localhost:5173`

Open **http://localhost:5173** in your browser.
