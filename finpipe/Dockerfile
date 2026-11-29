# finpipe batch job (Cloud Run Job). Build context: finpipe/
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY pyproject.toml ./
COPY src ./src
COPY sources.json ./
RUN pip install --no-compile . && useradd --create-home --uid 10001 finpipe

USER finpipe
ENV FINPIPE_SOURCES=/app/sources.json
ARG GIT_SHA=""
ENV GIT_SHA=${GIT_SHA}
ENTRYPOINT ["finpipe"]
CMD ["run"]
