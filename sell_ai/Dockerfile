# syntax=docker/dockerfile:1

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY sell_ai/requirements.txt ./sell_ai/requirements.txt
RUN pip install --upgrade pip && pip install -r sell_ai/requirements.txt

COPY sell_ai ./sell_ai
RUN useradd -r -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8003
CMD ["uvicorn", "sell_ai.main:app", "--host", "0.0.0.0", "--port", "8003"]
