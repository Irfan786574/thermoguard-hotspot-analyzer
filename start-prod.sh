#!/bin/sh
set -e

export PROJECT_ROOT=/app
export ML_URL=http://127.0.0.1:8000
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1

/opt/venv/bin/python -m uvicorn main:app --app-dir /app/webapp/ml_service --host 127.0.0.1 --port 8000 --workers 1 &

cd /app/webapp/server
exec node src/index.js
