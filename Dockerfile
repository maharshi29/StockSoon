FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM python:3.12-slim
COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 UV_LINK_MODE=copy
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* && useradd --create-home -u 10001 demand
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --extra full --extra explain
COPY . .
RUN uv sync --frozen --extra full --extra explain && mkdir -p runtime /tracking && chown -R demand:demand runtime /tracking
USER demand
CMD ["python","-m","stocksoon","serve"]
