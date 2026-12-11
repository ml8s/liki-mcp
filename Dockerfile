FROM python:3.12-slim@sha256:a0f57064cbdcd6285fa45f51237ab0b35ea8ebaed06a1f5973e89e19dfb86704

ARG GIT_SHA=unknown
ARG COMMIT=unknown
ARG BUILD_TIME=unknown
ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ARG PIP_DEFAULT_TIMEOUT=60

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_INDEX_URL=${PIP_INDEX_URL} \
    PIP_DEFAULT_TIMEOUT=${PIP_DEFAULT_TIMEOUT} \
    COUNSEL_BIND_HOST=0.0.0.0 \
    COUNSEL_MCP_GIT_SHA=${GIT_SHA}
WORKDIR /app
LABEL org.opencontainers.image.revision="${COMMIT}" \
      org.opencontainers.image.created="${BUILD_TIME}" \
      org.opencontainers.image.title="counsel-mcp" \
      org.opencontainers.image.description="Counsel MCP service"

COPY requirements.lock /tmp/requirements.lock
RUN python -m pip install --no-cache-dir --require-hashes -r /tmp/requirements.lock --require-hashes \
 && python -m pip check

COPY counsel /app/counsel
COPY tools/mingligo-contract-snapshot.json /app/tools/mingligo-contract-snapshot.json
COPY main.py /app/main.py

RUN useradd --uid 10001 --no-create-home liki
USER 10001
EXPOSE 8087
CMD ["sh", "-c", "exec python -m uvicorn main:app --host \"${COUNSEL_BIND_HOST:-0.0.0.0}\" --port \"${COUNSEL_BIND_PORT:-8087}\""]
