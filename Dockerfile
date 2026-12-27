# The learning site: its pages, the Python service and the labs. See deploy/kubernetes/README.md.

FROM node:22-slim AS pages
WORKDIR /web
COPY web/package.json web/package-lock.json web/.npmrc ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY install/requirements-web.txt install/
RUN pip install --no-cache-dir -r install/requirements-web.txt
COPY VERSION ./
COPY config/ config/
COPY config_templates/ config_templates/
COPY catalogs/ catalogs/
COPY netops_labs/ netops_labs/
COPY --from=pages /web/build/ web/build/
# COPY keeps the permissions of the build folder. The site runs as another user, who has to read these files.
RUN python -m compileall -q netops_labs \
    && chmod -R a+rX /app \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin netops \
    && install -d -o netops -g netops /data /backup

# The commit. The site backs up its database when this changes.
ARG BUILD=local
ENV NETOPS_BUILD=$BUILD NETOPS_HOST=0.0.0.0 NETOPS_PORT=8600 NETOPS_DATA_DIR=/data \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001
VOLUME /data
EXPOSE 8600
CMD ["python", "-m", "netops_labs.web"]
