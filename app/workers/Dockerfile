FROM ghcr.io/astral-sh/uv:0.13.7-python3.14-trixie-slim AS base
# Essentia needs libatomic, but its Python package does not contain it.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*
# The packages are outside /app, so that a mounted source folder does not hide them.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1
WORKDIR /app/workers
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache

# Run the tests from the repo root:
#   docker build --target test -t windhelm-workers-test app/workers
#   docker run --rm -v "$PWD/app:/app:ro" windhelm-workers-test
FROM base AS test
RUN uv sync --locked --no-cache
CMD ["pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS worker
COPY *.py ./
# A new volume takes its owner from this folder.
RUN install -d -o 1000 -g 1000 /data
# The API must use the same user, because both write to the shared storage.
USER 1000:1000
CMD ["python", "worker.py"]
