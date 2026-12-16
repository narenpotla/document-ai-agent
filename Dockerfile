FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit
COPY frontend/index.html frontend/tsconfig*.json frontend/vite.config.ts ./
COPY frontend/src/*.ts frontend/src/*.tsx frontend/src/index.css ./src/
RUN npm run build

FROM nginx:stable-bookworm@sha256:552e7481ca93ffccd046aa658dbbed22caefbc09c66fa7cd247cbb90b8a5c609 AS gateway
COPY deploy/nginx.conf /etc/nginx/nginx.conf
COPY --from=frontend /web/dist /srv/portal

FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1 AS api
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORTAL_MODE=production TZ=Asia/Kolkata
WORKDIR /app
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -c constraints.txt -r requirements.txt && pip check
COPY src/*.py ./src/
COPY scripts/indexes.py ./scripts/
RUN install -d -m 0755 -o 10001 /run/portal
USER 10001:10001
CMD ["python","-m","uvicorn","api:app","--app-dir","src","--uds","/run/portal/api.sock","--no-access-log","--no-proxy-headers","--limit-concurrency","48"]
