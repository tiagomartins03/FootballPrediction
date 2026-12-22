# Site (React) served as static files by nginx.
# Stage 1: build the React app
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Stage 2: serve dist/ with nginx. data/predictions.json is mounted at runtime (docker-compose.yml),
# so pipeline updates show up without rebuilding the image.
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
