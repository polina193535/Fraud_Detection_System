FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    postgresql-client \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt

ENV PROMETHEUS_MULTIPROC_DIR=/app/metrics_data
RUN mkdir -p ${PROMETHEUS_MULTIPROC_DIR}

RUN pip install --no-cache-dir -r /app/requirements.txt

COPY ./app /app/app
COPY ./app/db/alembic.ini /app/alembic.ini

RUN useradd --create-home appuser || true \
 && mkdir -p /app/metrics_data \
 && chown -R appuser:appuser /app/metrics_data /app/app /app/alembic.ini

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
