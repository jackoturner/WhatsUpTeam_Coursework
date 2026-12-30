FROM python:3.15-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

FROM base AS test
COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY app/ ./app/
COPY tests/ ./tests/
COPY pyproject.toml ./
# run the tests as a normal user, not root
RUN groupadd --system app \
    && useradd --system --gid app app \
    && chown -R app:app /app
USER app
CMD ["python", "-m", "pytest"]

FROM base AS application
RUN groupadd --system app \
    && useradd --system --gid app app \
    && mkdir -p /var/lib/whatsup/attachments \
    && chown -R app:app /var/lib/whatsup
# pip is not needed at run time and ships an old copy of setuptools (CVE-2025-47273)
RUN pip uninstall --yes --root-user-action=ignore pip
COPY --chown=app:app app/ ./app/
USER app
EXPOSE 8000

FROM application AS development
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "/app/app", "--reload-delay", "0.5"]

FROM application AS runtime
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
