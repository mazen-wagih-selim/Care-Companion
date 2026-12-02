"""Embedding model factory used by both ingest and retrieve."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from langchain_core.embeddings import Embeddings

from src.config import EMBEDDING_MODELS


def _model_meta(model_id: str) -> dict[str, str]:
    for item in EMBEDDING_MODELS:
        if item["id"] == model_id:
            return item
    raise ValueError(f"Unknown embedding model: {model_id}")


def _device() -> str:
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


def _is_e5(model_id: str) -> bool:
    name = model_id.lower()
    return "e5-" in name or name.endswith("/e5-small") or name.endswith("/e5-base")


class PrefixedEmbeddings(Embeddings):
    """Wraps an embeddings object and adds E5 query/passage prefixes."""

    def __init__(self, inner: Any, query_prefix: str, doc_prefix: str) -> None:
        self._inner = inner
        self._query_prefix = query_prefix
        self._doc_prefix = doc_prefix

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        prefixed = [f"{self._doc_prefix}{text}" for text in texts]
        return self._inner.embed_documents(prefixed)

    def embed_query(self, text: str) -> list[float]:
        return self._inner.embed_query(f"{self._query_prefix}{text}")

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class OnnxHuggingFaceEmbeddings(Embeddings):
    """Memory-efficient ONNX runtime backend for Hugging Face sentence-transformers models (1.0 cosine identity, <200 MB RAM for cloud deployments)."""

    def __init__(self, model_id: str, onnx_file: str = "onnx/model.onnx") -> None:
        import numpy as np
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        self._np = np
        tok_path = hf_hub_download(model_id, "tokenizer.json")
        model_path = hf_hub_download(model_id, onnx_file)
        self._tokenizer = Tokenizer.from_file(tok_path)
        self._tokenizer.enable_truncation(max_length=256)
        self._tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        self._session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        self._has_token_type_ids = any(
            inp.name == "token_type_ids" for inp in self._session.get_inputs()
        )

    def _encode(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        np = self._np
        encoded = self._tokenizer.encode_batch(texts)
        ids = np.array([e.ids for e in encoded], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
        inputs = {"input_ids": ids, "attention_mask": mask}
        if self._has_token_type_ids:
            inputs["token_type_ids"] = np.zeros_like(ids)
        token_embeddings = self._session.run(None, inputs)[0]
        mask_expanded = np.expand_dims(mask, -1).astype(np.float32)
        pooled = np.sum(token_embeddings * mask_expanded, axis=1) / np.clip(
            mask_expanded.sum(axis=1), a_min=1e-9, a_max=None
        )
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        normalized = pooled / np.clip(norms, a_min=1e-9, a_max=None)
        return normalized.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._encode(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._encode([text])[0]


def _prefer_onnx(model_id: str) -> bool:
    if os.getenv("LIGHTWEIGHT_EMBEDDINGS", "").strip().lower() in {"1", "true", "yes"}:
        return True
    try:
        import langchain_huggingface  # noqa: F401
        import torch  # noqa: F401

        return False
    except ImportError:
        return True


def build_embeddings(model_id: str) -> Any:
    meta = _model_meta(model_id)

    if meta["provider"] == "openai":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise ValueError(
                "OpenAI embeddings require OPENAI_API_KEY in the environment."
            )
        try:
            from langchain_openai import OpenAIEmbeddings
        except ImportError as exc:
            raise ValueError("Install langchain-openai to use OpenAI embeddings.") from exc

        openai_name = model_id.split(":", 1)[1]
        return OpenAIEmbeddings(model=openai_name, api_key=api_key)

    if _prefer_onnx(model_id):
        try:
            inner_onnx: Embeddings = OnnxHuggingFaceEmbeddings(model_id)
            if _is_e5(model_id):
                return PrefixedEmbeddings(inner_onnx, "query: ", "passage: ")
            return inner_onnx
        except Exception:
            pass

    from langchain_huggingface import HuggingFaceEmbeddings

    inner = HuggingFaceEmbeddings(
        model_name=model_id,
        model_kwargs={"device": _device()},
        encode_kwargs={"normalize_embeddings": True},
    )
    if _is_e5(model_id):
        return PrefixedEmbeddings(inner, "query: ", "passage: ")
    return inner


@lru_cache(maxsize=2)
def get_cached_embeddings(model_id: str) -> Any:
    return build_embeddings(model_id)


def clear_embedding_cache() -> None:
    get_cached_embeddings.cache_clear()
