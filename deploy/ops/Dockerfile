# The tool box for backups, restores and the restore drill: PostgreSQL's client tools, age, gpg and FINline's own
# code (the drill checks the audit chain with it). Built from the repository root (see deploy/compose.yml).
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client age gnupg ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY finline ./finline
RUN useradd --create-home appuser
USER appuser
