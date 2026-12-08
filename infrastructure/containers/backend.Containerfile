FROM docker.io/library/python:3.14.3-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.11.15 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --no-install-project
COPY backend ./backend
COPY scripts ./scripts
COPY institution.json ./institution.json
RUN useradd --uid 10001 --create-home app && mkdir /app/private && chown 10001:10001 /app/private && chmod 700 /app/private
USER 10001:10001
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
# Local development only. Production WSGI server/reverse proxy belongs to a later gate.
CMD ["python", "backend/manage.py", "runserver", "0.0.0.0:8000", "--noreload"]
