"""Markdown entity parsing and safe rendering."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .yaml_codec import dumps, loads


@dataclass
class MarkdownEntity:
    path: Path
    metadata: dict[str, Any]
    body: str

    @property
    def id(self) -> str:
        return str(self.metadata.get("id", ""))

    @property
    def type(self) -> str:
        return str(self.metadata.get("type", ""))

    @property
    def title(self) -> str:
        return str(self.metadata.get("title", ""))


def parse_markdown(path: Path) -> MarkdownEntity:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return MarkdownEntity(path, {}, text)
    lines = text.splitlines(keepends=True)
    try:
        end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration as exc:
        raise ValueError(f"Unclosed frontmatter: {path}") from exc
    metadata = loads("".join(lines[1:end]))
    body = "".join(lines[end + 1 :]).lstrip("\n")
    return MarkdownEntity(path, metadata, body)


def render_markdown(metadata: dict[str, Any], body: str) -> str:
    body = body.rstrip() + "\n"
    return "---\n" + dumps(metadata) + "---\n\n" + body
