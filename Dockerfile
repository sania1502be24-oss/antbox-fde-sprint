# Production-ready Dockerfile for cloud deployment (Render / Railway / Heroku)
FROM python:3.11-slim

WORKDIR /app

# System deps for psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY app/ /app/
COPY scripts/ /app/scripts/
COPY sql/ /app/sql/
COPY frontend/ /app/frontend/

ENV PYTHONUNBUFFERED=1
ENV PORT=8000

EXPOSE 8000

# Production server
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
