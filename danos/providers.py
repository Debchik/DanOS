"""Provider seams for future LLM and embedding integrations.

The local runtime is deterministic and usable without credentials. External
providers can implement these protocols later without changing entity
contracts or Planner/Executor APIs.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .indexes import hashed_vector


class EmbeddingProvider(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class LLMProvider(Protocol):
    def complete(self, prompt: str, *, system: str = "") -> str: ...


class LocalEmbeddingProvider:
    """Deterministic local fallback; no network or secret access required."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [hashed_vector(text)[0] for text in texts]


class UnconfiguredLLMProvider:
    def complete(self, prompt: str, *, system: str = "") -> str:
        raise RuntimeError("No LLM provider configured; use deterministic Planner tools or configure a provider")
