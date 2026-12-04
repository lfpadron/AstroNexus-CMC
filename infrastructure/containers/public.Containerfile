FROM docker.io/library/node:24.14.0-bookworm-slim AS build
WORKDIR /app/frontend/public-site
ENV ASTRO_TELEMETRY_DISABLED=1
COPY frontend/public-site/package*.json ./
RUN npm ci
COPY frontend/public-site ./
COPY institution.json /app/institution.json
COPY institution.schema.json /app/institution.schema.json
RUN npm run build
FROM docker.io/library/python:3.14.3-slim-bookworm
RUN useradd --uid 10001 --create-home app
WORKDIR /site
COPY --from=build /app/frontend/public-site/dist ./
COPY infrastructure/containers/serve_static.py /usr/local/bin/serve_static.py
USER 10001:10001
EXPOSE 4321
# Static local demo, independent of the backend.
CMD ["python", "/usr/local/bin/serve_static.py", "--port", "4321", "--bind", "0.0.0.0"]
