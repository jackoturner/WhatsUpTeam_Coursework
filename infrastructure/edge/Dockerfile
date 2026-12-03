# Edge of the cyber profile: the front-end served over TLS by an unprivileged nginx,
# the only service published on the host (80 -> HTTPS redirect, 443 app + /api proxy).
# Build context: src/frontend (same sources and steps as the front's own Dockerfile);
# the "edge" context (infrastructure/edge) brings the nginx configuration.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html tsconfig.json vite.config.ts ./
COPY src/ ./src/
RUN npm run build

FROM nginxinc/nginx-unprivileged:stable-alpine AS runtime
COPY --from=edge nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80 443
