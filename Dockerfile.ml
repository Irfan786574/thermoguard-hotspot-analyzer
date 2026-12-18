FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libimage-exiftool-perl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY webapp/ml_service/requirements.txt ./webapp/ml_service/requirements.txt

RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r webapp/ml_service/requirements.txt

COPY scripts ./scripts
COPY results ./results
COPY webapp/ml_service ./webapp/ml_service

ENV PROJECT_ROOT=/app
ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --app-dir webapp/ml_service --host 0.0.0.0 --port ${PORT:-8000}"]
