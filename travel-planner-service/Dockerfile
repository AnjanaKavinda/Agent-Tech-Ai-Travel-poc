FROM python:3.9-slim-buster

WORKDIR /app

COPY shared /app/shared
COPY travel-planner-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY travel-planner-service/main.py .
# COPY travel-planner-service/agents.py . # If you create separate agent files
# COPY travel-planner-service/workflow.py . # If you create separate workflow definition

EXPOSE 8004

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8004"]