FROM node:24-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-venv \
    python3-pip \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install lightweight Python ML dependencies into /opt/venv
RUN python3 -m venv /opt/venv
COPY webapp/ml_service/requirements-prod.txt ./webapp/ml_service/requirements-prod.txt
RUN /opt/venv/bin/pip install --no-cache-dir -r webapp/ml_service/requirements-prod.txt

# Install Node/Express server dependencies
COPY webapp/server/package*.json ./webapp/server/
RUN npm --prefix ./webapp/server ci --omit=dev

# Copy application code, scripts, and ONNX + RF models + CSV metrics
COPY scripts ./scripts
COPY results ./results
COPY webapp/ml_service ./webapp/ml_service
COPY webapp/server/src ./webapp/server/src
COPY start-prod.sh ./start-prod.sh

RUN sed -i 's/\r$//' ./start-prod.sh && chmod +x ./start-prod.sh && mkdir -p /app/webapp/server/data

ENV NODE_ENV=production \
    PORT=5000 \
    ML_URL=http://127.0.0.1:8000 \
    PROJECT_ROOT=/app

EXPOSE 5000

CMD ["/app/start-prod.sh"]
