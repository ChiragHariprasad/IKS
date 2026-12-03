FROM python:3.12-slim

WORKDIR /app
RUN pip install --no-cache-dir uv

COPY pyproject.toml README.md uv.lock ./
COPY src ./src
COPY worker ./worker
COPY data ./data
COPY research ./research
COPY scripts ./scripts

RUN uv sync --frozen --no-dev
EXPOSE 8000
CMD ["uv", "run", "uvicorn", "beyond_panchanga.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
