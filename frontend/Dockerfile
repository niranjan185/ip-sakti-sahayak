# =============================================================================
# IP-SAKTI Sahayak — Frontend Dockerfile (Phase 8.5)
# Multi-stage build for React/Vite production distribution with Nginx.
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Build & Bundle Compilation Stage
# -----------------------------------------------------------------------------
FROM node:20-alpine AS builder

WORKDIR /app

# Copy dependency specifications
COPY frontend/package*.json ./

# Install frontend dependencies cleanly
RUN npm install --no-audit --no-fund

# Copy frontend source code
COPY frontend/ ./

# Pass production API URL (empty string enables same-origin relative proxying through Nginx)
ENV VITE_API_BASE_URL=""
ENV NODE_ENV="production"

# Compile production bundle with Vite into /app/dist
RUN npm run build


# -----------------------------------------------------------------------------
# Stage 2: Hardened Nginx Runtime Stage
# -----------------------------------------------------------------------------
FROM nginx:1.27-alpine AS runtime

LABEL org.opencontainers.image.title="IP-SAKTI Sahayak Frontend" \
      org.opencontainers.image.description="React/Vite Production Web Application with Nginx" \
      org.opencontainers.image.version="0.1.0" \
      org.opencontainers.image.licenses="Apache-2.0"

# Install curl for health check probing
RUN apk add --no-cache curl

# Remove default static files
RUN rm -rf /usr/share/nginx/html/* /etc/nginx/conf.d/default.conf

# Copy custom Nginx configuration
COPY frontend/nginx.conf /etc/nginx/nginx.conf

# Copy compiled static assets from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Prepare temporary directories with correct write permissions for non-root execution
RUN mkdir -p /var/cache/nginx /var/log/nginx /tmp && \
    chmod -R 777 /var/cache/nginx /var/log/nginx /tmp /usr/share/nginx/html

# Expose HTTP port
EXPOSE 80

# Health check verifying Nginx is serving index.html
HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:80/ || exit 1

CMD ["nginx", "-g", "daemon off;"]

