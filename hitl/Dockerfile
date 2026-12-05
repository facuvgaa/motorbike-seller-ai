# syntax=docker/dockerfile:1

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY hitl/requirements.txt ./hitl/requirements.txt
RUN pip install --upgrade pip && pip install -r hitl/requirements.txt

COPY hitl ./hitl
RUN useradd -r -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8004
CMD ["uvicorn", "hitl.main:app", "--host", "0.0.0.0", "--port", "8004"]
