FROM node:24.14.1-bookworm-slim AS web
WORKDIR /build
COPY cloud/eto/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY cloud/eto/web/tsconfig.json cloud/eto/web/index.html ./
COPY cloud/eto/web/src/ ./src/
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY cloud/eto/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY gateway/eto_gateway ./eto_gateway
COPY cloud/eto/eto_dashboard ./eto_dashboard
COPY --from=web /build/dist /app/web
USER 10001:10001
CMD ["python", "-m", "uvicorn", "eto_dashboard.api:from_file", "--factory", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
