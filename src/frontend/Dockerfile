FROM node:22-alpine AS base
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci && chown -R node:node /app
COPY --chown=node:node index.html tsconfig.json vite.config.ts ./
COPY --chown=node:node src/ ./src/
USER node

FROM base AS development
EXPOSE 8080
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "8080", "--strictPort"]

FROM base AS build
RUN npm run build

FROM nginxinc/nginx-unprivileged:stable-alpine AS runtime
USER root
# Install security fixes released after the base image was published.
RUN apk upgrade --no-cache
# njs ships with this image. It replaces the product name in the Server header.
RUN sed -i '1i load_module modules/ngx_http_js_module.so;' /etc/nginx/nginx.conf
USER 101
COPY server-header.js /etc/nginx/njs/server-header.js
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
