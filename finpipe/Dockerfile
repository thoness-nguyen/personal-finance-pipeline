# finpipe batch job (Cloud Run Job): sheet -> GCS -> BigQuery raw, then dbt build.
# Build context is the repo root:  docker build -f finpipe/Dockerfile .
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY finpipe/pyproject.toml finpipe/sources.json ./
COPY finpipe/src ./src
RUN pip install --no-compile ".[dbt]" && useradd --create-home --uid 10001 finpipe

COPY transformation/dbt ./dbt

USER finpipe
ENV FINPIPE_SOURCES=/app/sources.json \
    FINPIPE_DBT_DIR=/app/dbt
ARG GIT_SHA=""
ENV GIT_SHA=${GIT_SHA}
ENTRYPOINT ["finpipe"]
CMD ["run"]
