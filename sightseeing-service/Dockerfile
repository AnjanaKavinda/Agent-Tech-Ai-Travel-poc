FROM python:3.9-slim-buster

WORKDIR /app

COPY shared /app/shared
COPY sightseeing-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY sightseeing-service/main.py .

EXPOSE 8007

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8007"]