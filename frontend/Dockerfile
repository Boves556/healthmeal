FROM node:24-bookworm-slim AS dependencies
WORKDIR /app
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN npm install --global pnpm@11.13.0 && pnpm install --frozen-lockfile

FROM dependencies AS source
COPY index.html tsconfig*.json vite.config.ts ./
COPY src/ ./src/

FROM source AS test
COPY tests/ ./tests/
ENV CI=true
CMD ["sh", "-c", "pnpm test && pnpm exec tsc -b"]

FROM source AS build
ENV VITE_API_URL=/api
RUN pnpm run build

FROM alpine:3.24 AS runtime
RUN apk upgrade --no-cache busybox busybox-binsh ssl_client libcrypto3 libssl3 \
    && apk add --no-cache 'nginx>=1.30.7-r0'
COPY nginx-runtime.conf /etc/nginx/nginx.conf
COPY nginx.conf /etc/nginx/healthmeal.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
USER nginx
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 CMD ["wget", "-q", "-T", "2", "-O", "/dev/null", "http://127.0.0.1:8080/healthz"]
CMD ["nginx", "-g", "daemon off;"]
