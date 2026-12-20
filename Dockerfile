# НЕ перевірено збіркою. Базовий образ під FastAPI/Celery/бот-процеси,
# описані в docker-compose.yml.
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY report_builder ./report_builder

CMD ["uvicorn", "report_builder.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
