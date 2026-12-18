FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libimage-exiftool-perl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 user

WORKDIR /app

ENV HOME=/home/user \
    MPLCONFIGDIR=/tmp/matplotlib \
    TORCH_HOME=/tmp/torch \
    PROJECT_ROOT=/app \
    PORT=7860

COPY webapp/ml_service/requirements.txt ./webapp/ml_service/requirements.txt

RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r webapp/ml_service/requirements.txt

COPY --chown=user:user scripts ./scripts
COPY --chown=user:user results ./results
COPY --chown=user:user webapp/ml_service ./webapp/ml_service

RUN chown -R user:user /app

USER user
EXPOSE 7860

CMD ["sh", "-c", "uvicorn main:app --app-dir webapp/ml_service --host 0.0.0.0 --port ${PORT:-7860}"]
