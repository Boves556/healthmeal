FROM python:3.12-slim-trixie@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN groupadd --gid 10001 healthmeal && useradd --uid 10001 --gid healthmeal --no-create-home --shell /usr/sbin/nologin healthmeal
COPY requirements.txt ./
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt
RUN apt-get update \
    && apt-get install -y --no-install-recommends --only-upgrade libzstd1 \
    && rm -rf /var/lib/apt/lists/*
COPY app/ ./app/
COPY alembic.ini ./
COPY migrations/ ./migrations/

FROM base AS test
COPY requirements-test.txt ./
COPY pyproject.toml ./
RUN pip install --no-cache-dir --only-binary=:all: -r requirements-test.txt
COPY tests/ ./tests/
COPY evaluation/ ./evaluation/
RUN install -d -o healthmeal -g healthmeal /app/reports
USER healthmeal
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS runtime
USER healthmeal
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
CMD ["python", "-m", "app.server", "--host", "0.0.0.0", "--port", "8000"]
