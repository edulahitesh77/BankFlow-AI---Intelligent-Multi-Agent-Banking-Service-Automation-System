# BankFlow AI - Frontend Dockerfile (Phase 10)
FROM node:20-alpine AS build

WORKDIR /app
COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build

# Nginx production runtime
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --chmod=755 browser-mode.sh /docker-entrypoint.d/40-browser-mode.sh
EXPOSE 443
CMD ["nginx", "-g", "daemon off;"]
