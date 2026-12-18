FROM node:22-alpine AS frontend
RUN corepack enable
WORKDIR /src/frontend
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm run build

FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY relay/ relay/
COPY --from=frontend /src/relay/static relay/static
RUN pip install --no-cache-dir .
ENV RELAY_DATA_DIR=/data RELAY_API_HOST=0.0.0.0
VOLUME /data
EXPOSE 8765
CMD ["python", "-m", "relay"]
