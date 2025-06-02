FROM python:3.9-slim-buster

WORKDIR /app

COPY shared /app/shared
COPY user-service/requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends \
    unixodbc-dev \
    # Replace with your specific ODBC driver for MSSQL if not 17:
    # wget https://packages.microsoft.com/config/debian/10/prod.list -O /etc/apt/sources.list.d/mssql-release.list \
    # curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add - \
    # apt-get update \
    # ACCEPT_EULA=Y apt-get install -y msodbcsql17 mssql-tools \
    # rm -rf /var/lib/apt/lists/*
    # Or, simpler for local testing if you don't need the exact driver:
    # unixodbc-dev
    # This part depends on your host OS and Docker environment for pyodbc
    # Often, python:3.9-buster is enough if pyodbc is built against default libs.
    # For production, ensure the correct driver is installed within the container.
    && pip install --no-cache-dir -r requirements.txt \
    && rm -rf /var/lib/apt/lists/*

COPY user-service/main.py .
COPY user-service/models.py .
COPY user-service/db.py .

EXPOSE 8002

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002"]