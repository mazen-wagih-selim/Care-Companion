FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    LIGHTWEIGHT_EMBEDDINGS=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (compatible with Render & Hugging Face Spaces Docker)
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH="/home/user/.local/bin:${PATH}" \
    HF_HOME="/home/user/.cache/huggingface"

WORKDIR /app

# Install lean cloud dependencies (ONNX Runtime instead of 2GB PyTorch, <200MB RAM on Render Free Tier)
COPY --chown=user:user requirements-cloud.txt /app/requirements-cloud.txt
RUN pip install --user -r /app/requirements-cloud.txt

# Pre-cache the ONNX embedding model & tokenizer at build time so cold starts take <0.1s
RUN python -c "from huggingface_hub import hf_hub_download; hf_hub_download('sentence-transformers/all-MiniLM-L6-v2', 'tokenizer.json'); hf_hub_download('sentence-transformers/all-MiniLM-L6-v2', 'onnx/model.onnx')"

COPY --chown=user:user app /app/app
COPY --chown=user:user src /app/src
COPY --chown=user:user data /app/data
COPY --chown=user:user chroma /app/chroma
COPY --chown=user:user questions_to_use.md README.md requirements.txt run.py run_agent_pipeline.py /app/

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.cloud_app:app --host 0.0.0.0 --port ${PORT:-7860}"]
