FROM node:22-bookworm-slim AS ui
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m brief && mkdir /data && chown brief /data
COPY analysis_engine.py server.py ./
COPY --from=ui /web/out ./web/out
USER brief
ENV DATABASE_URL=sqlite:////data/briefready.db
EXPOSE 8000
CMD ["sh","-c","exec python -m uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}"]
