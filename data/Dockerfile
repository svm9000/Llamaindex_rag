# Start from pre-built shared foundation (llama-index, sentence-transformers)
FROM rag-base-image

WORKDIR /app

# Copy metadata first (Docker layer caching)
COPY pyproject.toml uv.lock ./

# Copy source code
COPY api/ /app/api/           
COPY data/ /app/data/         
COPY README.md /app/README.md

# Fix sibling imports (data.py → api.rag)
ENV PYTHONPATH="/app/api:${PYTHONPATH}"

# Install data_ingest extra (arxiv from toml) - no project install
#RUN uv sync --extra data_ingest --no-cache
RUN uv pip install --system "arxiv>=2.2.0,<3"

# 🔥 SINGLE LINE
ARG EMBEDDING_MODEL
RUN python -c "import os;from llama_index.embeddings.huggingface import HuggingFaceEmbedding;os.makedirs('/app/cache',exist_ok=True);embed_model=HuggingFaceEmbedding(model_name='${EMBEDDING_MODEL}',cache_folder='/app/cache');print('✅ Model ${EMBEDDING_MODEL} baked into image!')"

# Use direct python (avoid uv sync isolation issues)
ENTRYPOINT ["python", "data/data.py"]