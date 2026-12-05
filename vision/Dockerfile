# syntax=docker/dockerfile:1

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY vision/requirements.txt ./vision/requirements.txt
RUN pip install --upgrade pip && pip install -r vision/requirements.txt

COPY vision ./vision
RUN useradd -r -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8002
CMD ["uvicorn", "vision.main:app", "--host", "0.0.0.0", "--port", "8002"]
