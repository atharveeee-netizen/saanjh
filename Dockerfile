FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY ai_forecasting ./ai_forecasting
COPY artifacts ./artifacts
COPY backend ./backend
COPY config ./config
COPY dashboard ./dashboard
COPY gateway ./gateway
COPY schemas ./schemas
COPY scripts ./scripts
COPY simulation ./simulation

EXPOSE 8000 8501

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
