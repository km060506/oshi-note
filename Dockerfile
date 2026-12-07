FROM public.ecr.aws/docker/library/python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    DB_PATH=/data/oshi.sqlite3

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
 && mkdir -p /data \
 && chmod 0777 /data

COPY src/ ./src/

EXPOSE 8000

CMD ["sh", "-c", "mkdir -p $(dirname \"${DB_PATH:-/data/oshi.sqlite3}\") && exec uvicorn oshinote.app:app --host 0.0.0.0 --port \"${PORT:-8000}\" --workers 1 --no-access-log"]
