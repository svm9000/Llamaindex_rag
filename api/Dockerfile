# Start from the shared base image that already has
# heavy deps: sentence-transformers, torch, llama-index, qdrant-client, etc.
FROM rag-base-image

# Use /app as the root directory for the project (not /api)
WORKDIR /app

# Copy dependency files first so Docker can cache this layer:
# - pyproject.toml defines the project and deps.
# - uv.lock pins versions so reinstall behavior is stable.
COPY pyproject.toml uv.lock ./

# Copy the files that setuptools expects to exist:
# - README.md (for `readme = "README.md"`)
# - data/ (for `packages = ["api", "data"]`)
# - api/ (for `packages = ["api", "data"]` and the FastAPI app)
COPY README.md /app/README.md
COPY api/ /app/api/
COPY data/ /app/data/

# Install dependencies using uv plus the "api" extra:
# - This also builds the local `local-rag-llamaindex` package in `/app`,
#   including `api/` and `data/` (if present).
# Install core (heavy deps) + api (FastAPI) extras
#RUN uv sync --extra api

# Install FastAPI to base image's global Python
#RUN pip install --no-cache-dir "fastapi[standard]" "pydantic>=2.12.5" "ollama>=0.6.1"
RUN uv pip install --system \
    "fastapi[standard]>=0.115.12,<1" \
    "pydantic>=2.12.5,<3" \
    "ollama>=0.6.1,<1"

# Fix rag.py import (sibling module)
ENV PYTHONPATH="/app/api:${PYTHONPATH}"


# Make sure the .venv executables (fastapi, uvicorn, etc.) are on PATH
#ENV PATH="/app/.venv/bin:${PATH}"

# Add api/ to Python path for rag.py import
#ENV PYTHONPATH="/app/api:${PYTHONPATH}"

# Expose port 80 so the outside world can reach the FastAPI app.
EXPOSE 80

# Run the FastAPI app in dev‑like mode with auto‑reload:
# - `--reload` makes the server restart when code changes (good for dev).
# - Later, in production‑like environment, remove `--reload` from this line
#   but keep everything else unchanged.
CMD ["fastapi", "run", "api/main.py", "--host", "0.0.0.0", "--port", "80", "--reload"]