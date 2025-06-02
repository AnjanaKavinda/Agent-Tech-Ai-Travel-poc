FROM python:3.9-slim-buster

WORKDIR /app

COPY shared /app/shared
COPY flight-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY flight-service/main.py .

EXPOSE 8005

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8005"]