# Python service Dockerfile (use this for each service)
FROM mirror.gcr.io/library/python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# OS deps (if you need others, add here)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl ca-certificates && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements first (path is relative to the build context!)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the service code
COPY . .

# Default command — your compose will override for migrations if needed
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
