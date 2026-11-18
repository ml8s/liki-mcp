FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    LIKI_BIND_HOST=0.0.0.0

ENV LIKI_BIND_HOST=0.0.0.0
WORKDIR /app
COPY requirements-counsel.txt requirements-gateway.txt /tmp/
RUN python -m pip install --no-cache-dir -r /tmp/requirements-counsel.txt -r /tmp/requirements-gateway.txt \
 && python -m pip check

COPY counsel /app/counsel
COPY gateway /app/gateway
COPY main.py /app/main.py

RUN useradd --uid 10001 --no-create-home liki
USER 10001
EXPOSE 8087
CMD ["python", "-m", "uvicorn", "main:app", "--host", "${LIKI_BIND_HOST:-0.0.0.0}", "--port", "8087"]
