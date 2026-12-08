# --- STAGE 1: BUILD ---
# Build stage only (not shipped): Node 24 LTS on Alpine.
# This ensures you get the latest security fixes for the Node runtime and the Alpine OS packages.
FROM node:24-alpine AS build
WORKDIR /app

# Ensure OS packages are up-to-date right before installing dependencies
# This helps catch any OS-level CVEs that were fixed recently.
RUN apk update && apk upgrade --no-cache

COPY ui/package*.json ./
# Use 'npm ci' to ensure deterministic builds based on package-lock.json
RUN npm ci
# Run any internal dependency audits here
# RUN npm audit --audit-level=high || exit 1

COPY ui ./
RUN npm run build

# --- STAGE 2: PRODUCTION (Runtime) ---
# The official "unprivileged" Nginx image is built to run as a non-root user:
# pid file, cache and temp dirs are writable by uid 101, and it listens on 8080
# (ports below 1024 need root). The plain nginx image fails to start as non-root.
# Pinned to the 1.31 mainline (nginx's recommended line): patch releases
# (security fixes) arrive on rebuild, a new minor version is a deliberate change.
# 1.30 (stable) was dropped when its image lagged behind 4 critical CVE fixes.
FROM nginxinc/nginx-unprivileged:1.31-alpine

# OS package updates need root; switch back to the unprivileged user afterwards
USER root
RUN apk update && apk upgrade --no-cache
USER 101

# Copy built assets
COPY --from=build --chown=101:101 /app/dist /usr/share/nginx/html
# nginx.conf is a template: the entrypoint fills in the TANKIQ_ variables at
# start and writes /etc/nginx/conf.d/default.conf (rate limits on by default)
ENV TANKIQ_RATE_LIMIT=on     NGINX_ENVSUBST_FILTER=^TANKIQ_
COPY nginx.conf /etc/nginx/templates/default.conf.template

EXPOSE 8080

# # Healthcheck for frontend 
# HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
#  CMD wget --spider -q http://localhost || exit 1