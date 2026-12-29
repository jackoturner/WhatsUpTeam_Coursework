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

# --- Module build (SR-CONF-02): compile headers-more against this image's EXACT nginx, with
# --with-compat so the .so loads into the stock binary. It lets the edge replace the "Server"
# header with a neutral decoy instead of advertising "nginx" (the banner then carries neither
# the product name nor the version).
FROM nginxinc/nginx-unprivileged:stable-alpine AS modbuild
ARG HEADERS_MORE_VERSION=0.37
USER root
RUN set -eux; \
    nginx_version="$(nginx -v 2>&1 | sed -n 's|.*nginx/||p')"; \
    apk add --no-cache --virtual .build gcc libc-dev make pcre2-dev zlib-dev openssl-dev curl; \
    cd /tmp; \
    curl -fsSL "https://nginx.org/download/nginx-${nginx_version}.tar.gz" | tar xz; \
    curl -fsSL "https://github.com/openresty/headers-more-nginx-module/archive/refs/tags/v${HEADERS_MORE_VERSION}.tar.gz" | tar xz; \
    cd "nginx-${nginx_version}"; \
    ./configure --with-compat --add-dynamic-module="../headers-more-nginx-module-${HEADERS_MORE_VERSION}"; \
    make modules; \
    cp objs/ngx_http_headers_more_filter_module.so /tmp/

FROM nginxinc/nginx-unprivileged:stable-alpine AS runtime
USER root
COPY --from=modbuild /tmp/ngx_http_headers_more_filter_module.so /usr/lib/nginx/modules/
# load_module must sit in nginx's main context (the server file is included under http).
RUN sed -i '1i load_module /usr/lib/nginx/modules/ngx_http_headers_more_filter_module.so;' /etc/nginx/nginx.conf
USER 101
COPY --from=edge nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80 443
