"""Embedding backends: remote open models, with a local hashing fallback."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

from open_agent_stack.config import AppConfig
from open_agent_stack.llm.client import OpenAICompatClient

_TOKEN = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    dimensions: int

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashEmbedder:
    """Deterministic bag-of-tokens hashing. No model download required."""

    def __init__(self, dimensions: int = 256) -> None:
        self.dimensions = dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = _TOKEN.findall(text.lower())
        if not tokens:
            return vector
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "little") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        return _l2_normalize(vector)


class RemoteEmbedder:
    def __init__(self, client: OpenAICompatClient, model: str, dimensions: int) -> None:
        self.client = client
        self.model = model
        self.dimensions = dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = await self.client.embed(texts, self.model)
        if vectors:
            self.dimensions = len(vectors[0])
        return [_l2_normalize(vector) for vector in vectors]


class AutoEmbedder:
    """Try a local embedding model, then fall back to hashing."""

    def __init__(self, remote: RemoteEmbedder, fallback: HashEmbedder) -> None:
        self.remote = remote
        self.fallback = fallback
        self.dimensions = fallback.dimensions
        self._use_remote = True

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if self._use_remote:
            try:
                vectors = await self.remote.embed(texts)
                self.dimensions = self.remote.dimensions
                return vectors
            except Exception:
                self._use_remote = False
        return await self.fallback.embed(texts)


def build_embedder(config: AppConfig, client: OpenAICompatClient | None = None) -> Embedder:
    fallback = HashEmbedder(config.embeddings.dimensions)
    backend = config.embeddings.backend.lower()
    if backend == "hash" or client is None:
        return fallback
    remote = RemoteEmbedder(client, config.embeddings.model, config.embeddings.dimensions)
    if backend == "ollama" or backend == "remote":
        return remote
    return AutoEmbedder(remote, fallback)


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True))


def _l2_normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]
