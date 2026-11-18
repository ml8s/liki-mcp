ARG BASE_IMAGE
FROM ${BASE_IMAGE}

ARG DEPLOYMENT_DIR=/deployment
ARG COMMIT=unknown
ARG BUILD_TIME=unknown

COPY deployment/ ${DEPLOYMENT_DIR}/
COPY skills/ /skills/

LABEL org.opencontainers.image.revision="${COMMIT}" \
      org.opencontainers.image.created="${BUILD_TIME}" \
      org.opencontainers.image.title="liki-expert" \
      org.opencontainers.image.description="Single aggregate Liki expert deployment"
