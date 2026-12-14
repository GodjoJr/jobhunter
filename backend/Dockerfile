FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
WORKDIR /app/backend
ENV UV_PROJECT_ENVIRONMENT=/venv PATH=/venv/bin:$PATH
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-install-project
COPY backend/ ./
COPY db/ /app/db/
RUN uv sync --frozen
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn jobhunter.api.main:app --host 0.0.0.0 --port 8000"]
