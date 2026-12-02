FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (compatible with Hugging Face Spaces Docker & Render)
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH="/home/user/.local/bin:${PATH}" \
    HF_HOME="/home/user/.cache/huggingface"

WORKDIR /app

# Install lightweight CPU-only PyTorch first to keep image compact and fast
RUN pip install --user torch --index-url https://download.pytorch.org/whl/cpu

COPY --chown=user:user requirements.txt /app/requirements.txt
RUN pip install --user -r /app/requirements.txt

# Pre-cache the active embedding model so cold starts & retrieval queries are instant
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

COPY --chown=user:user app /app/app
COPY --chown=user:user src /app/src
COPY --chown=user:user data /app/data
COPY --chown=user:user chroma /app/chroma
COPY --chown=user:user questions_to_use.md README.md run.py run_agent_pipeline.py /app/

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.cloud_app:app --host 0.0.0.0 --port ${PORT:-7860}"]
