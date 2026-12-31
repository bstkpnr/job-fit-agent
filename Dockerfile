FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY README.md ./README.md
COPY profile.json ./profile.json
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"
RUN python -c "from job_fit_agent.match import get_model; get_model()"
CMD ["uvicorn", "job_fit_agent.api:app", "--host", "0.0.0.0", "--port", "8000"]