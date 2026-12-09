FROM node:22-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --registry=https://registry.npmmirror.com

COPY . .

ARG VITE_API_BASE_URL=/api
ARG VITE_AUTH_ENABLED=true
ARG VUE_APP_AMAP_JS_KEY=
ARG VUE_APP_AMAP_SECURITY_CODE=

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_AUTH_ENABLED=$VITE_AUTH_ENABLED \
    VUE_APP_AMAP_JS_KEY=$VUE_APP_AMAP_JS_KEY \
    VUE_APP_AMAP_SECURITY_CODE=$VUE_APP_AMAP_SECURITY_CODE

# Skip vue-tsc in image build so deploy is not blocked by pre-existing type debts.
# CI still runs `npm run type-check` / `npm run build`.
RUN npx vite build

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=3s --retries=10 \
  CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
