FROM python:3.9-slim-buster

WORKDIR /app

COPY shared /app/shared
COPY transport-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY transport-service/main.py .

EXPOSE 8009

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8009"]