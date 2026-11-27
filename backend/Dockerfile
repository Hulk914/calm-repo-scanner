FROM node:24.21.0-bookworm-slim@sha256:d6aa754f16b3197301076f047b5def2f02ea1dbbc2ca920407d46d7ec7f87b20 AS architecture-tools
ENV PUPPETEER_SKIP_DOWNLOAD=true
WORKDIR /tools
COPY tools/package.json tools/package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund

FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends git chromium ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home archlens
COPY --from=architecture-tools /usr/local/bin/node /usr/local/bin/node
COPY --from=architecture-tools /tools /app/tools
WORKDIR /app/backend
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy \
    PATH="/app/backend/.venv/bin:$PATH" CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev \
    && mkdir -p /data/db /data/repos /data/artifacts /app/architecture /app/samples \
    && chown -R archlens:archlens /data
COPY --chown=archlens:archlens backend/app ./app
COPY --chown=archlens:archlens architecture /app/architecture
COPY --chown=archlens:archlens samples /app/samples
USER archlens
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
