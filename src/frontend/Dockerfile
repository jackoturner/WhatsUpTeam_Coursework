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

# The nginx-unprivileged image still ships nginx 1.30.6, which has known vulnerabilities.
FROM nginx:stable-alpine AS runtime
# Install system security fixes, then let nginx run as its unprivileged user (101).
RUN apk upgrade --no-cache \
    && sed -i -e '/^user /d' -e 's|^pid .*|pid /tmp/nginx.pid;|' /etc/nginx/nginx.conf \
    && chown -R 101:0 /etc/nginx /var/cache/nginx
USER 101
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
