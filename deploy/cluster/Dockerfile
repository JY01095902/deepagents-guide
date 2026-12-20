FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project && \
    uv pip install fastapi==0.116.1 uvicorn==0.35.0 langgraph-checkpoint-mongodb==0.5.1 redis==6.4.0 && uv pip check
COPY examples/08-engineering/travel_app ./travel_app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "travel_app.cluster:create_cluster_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
