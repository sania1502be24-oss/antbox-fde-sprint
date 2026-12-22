FROM python:3.11-slim

WORKDIR /app

# System deps for psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ /app/
COPY scripts/ /app/scripts/
COPY sql/ /app/sql/
COPY frontend/ /app/frontend/

ENV PYTHONUNBUFFERED=1
EXPOSE 8000
