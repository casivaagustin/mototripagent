"""Embeddings de los tips (ADR-0012): modelo multilingüe local vía fastembed (ONNX, sin PyTorch)."""

import functools
import os

from app import config

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # 384 dimensiones
CACHE = os.getenv("EMBEDDINGS_CACHE") or str(config.CACHE_DIR / "models")


@functools.cache
def _model():
    from fastembed import TextEmbedding

    return TextEmbedding(MODEL, cache_dir=CACHE)


def embed(text: str) -> list[float]:
    return next(iter(_model().embed([text]))).tolist()
