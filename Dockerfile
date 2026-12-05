FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN addgroup --system saanjh && adduser --system --ingroup saanjh saanjh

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

RUN chown -R saanjh:saanjh /app

USER saanjh

EXPOSE 8000 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/meta', timeout=3)"

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
