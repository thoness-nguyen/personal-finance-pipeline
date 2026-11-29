# Finance dashboard (Cloud Run service). Build context: visualization/streamlit_app/
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt && useradd --create-home --uid 10001 app
COPY app.py ./
COPY utils ./utils
COPY views ./views
USER app
# Sign-in settings arrive as /app/.streamlit/secrets.toml (Secret Manager volume on Cloud Run).
ENV STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_CLIENT_TOOLBAR_MODE=viewer \
    STREAMLIT_THEME_BASE=dark \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
ARG GIT_SHA=""
ENV GIT_SHA=${GIT_SHA}
CMD ["sh", "-c", "streamlit run app.py --server.port=${PORT:-8080} --server.address=0.0.0.0"]
