"""Rebuildable entity, FTS5 and graph indexes."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

from .storage import Vault, link_id


WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]+)?\]\]")
TOKEN_RE = re.compile(r"[\w-]+", re.UNICODE)


def index_path(vault: Vault) -> Path:
    return vault.root / "00_System" / "indexes" / "danos.sqlite3"


class Index:
    def __init__(self, vault: Vault):
        self.vault = vault
        self.path = index_path(vault)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def rebuild(self) -> int:
        self.vault.ensure_layout()
        connection = self.connect()
        try:
            connection.executescript(
                """
                DROP TABLE IF EXISTS entities;
                DROP TABLE IF EXISTS links;
                DROP TABLE IF EXISTS vectors;
                DROP TABLE IF EXISTS entity_fts;
                CREATE TABLE entities (
                    id TEXT PRIMARY KEY, type TEXT NOT NULL, title TEXT, path TEXT NOT NULL,
                    area TEXT, project TEXT, status TEXT, sensitivity TEXT, metadata_json TEXT NOT NULL,
                    body TEXT NOT NULL, updated TEXT
                );
                CREATE TABLE links (source_id TEXT NOT NULL, target_id TEXT NOT NULL, relation TEXT NOT NULL);
                CREATE TABLE vectors (entity_id TEXT PRIMARY KEY, vector_json TEXT NOT NULL, tokens_json TEXT NOT NULL);
                CREATE VIRTUAL TABLE entity_fts USING fts5(id UNINDEXED, title, body, tags, area, project, status);
                """
            )
            entities = self.vault.entities()
            for entity in entities:
                metadata = entity.metadata
                area = link_id(metadata.get("area"))
                project = link_id(metadata.get("project"))
                connection.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (entity.id, entity.type, entity.title, str(entity.path.relative_to(self.vault.root)), area, project, metadata.get("status"), metadata.get("sensitivity", "private"), json.dumps(metadata, ensure_ascii=False), entity.body, str(metadata.get("updated", ""))),
                )
                connection.execute(
                    "INSERT INTO entity_fts VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (entity.id, entity.title, entity.body, " ".join(str(tag) for tag in metadata.get("tags", []) or []), area, project, str(metadata.get("status", ""))),
                )
                vector, tokens = hashed_vector(entity.title + "\n" + entity.body)
                connection.execute("INSERT INTO vectors VALUES (?, ?, ?)", (entity.id, json.dumps(vector), json.dumps(tokens, ensure_ascii=False)))
                for relation, values in relationship_values(metadata):
                    for value in values:
                        target = link_id(value)
                        if target:
                            connection.execute("INSERT INTO links VALUES (?, ?, ?)", (entity.id, target, relation))
                for target in WIKILINK_RE.findall(entity.body):
                    connection.execute("INSERT INTO links VALUES (?, ?, ?)", (entity.id, target.strip(), "wikilink"))
            connection.commit()
            return len(entities)
        finally:
            connection.close()

    def ensure(self) -> None:
        if not self.path.exists():
            self.rebuild()

    def exact(self, entity_id: str) -> dict[str, Any] | None:
        self.ensure()
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
            return dict(row) if row else None

    def metadata_query(self, *, entity_type: str | None = None, status: str | None = None, area: str | None = None, project: str | None = None) -> list[dict[str, Any]]:
        self.ensure()
        clauses, values = [], []
        for name, value in (("type", entity_type), ("status", status), ("area", area), ("project", project)):
            if value:
                clauses.append(f"{name} = ?")
                values.append(value)
        sql = "SELECT * FROM entities" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY updated DESC, id"
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(sql, values)]

    def fts(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        self.ensure()
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT entities.*, bm25(entity_fts) AS rank FROM entity_fts JOIN entities ON entities.id = entity_fts.id WHERE entity_fts MATCH ? ORDER BY rank LIMIT ?",
                (fts_query(query), limit),
            ).fetchall()
            return [dict(row) for row in rows]

    def semantic(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        self.ensure()
        query_vector, query_tokens = hashed_vector(query)
        query_set = set(query_tokens)
        with self.connect() as connection:
            candidates = connection.execute("SELECT entities.*, vectors.vector_json, vectors.tokens_json FROM vectors JOIN entities ON entities.id = vectors.entity_id").fetchall()
        scored = []
        for row in candidates:
            vector = json.loads(row["vector_json"])
            tokens = set(json.loads(row["tokens_json"]))
            cosine = sum(a * b for a, b in zip(query_vector, vector))
            overlap = len(query_set & tokens) / max(1, len(query_set))
            scored.append((0.7 * cosine + 0.3 * overlap, dict(row)))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [{**row, "semantic_score": score} for score, row in scored[:limit]]

    def neighbors(self, entity_id: str, hops: int = 1) -> list[dict[str, Any]]:
        self.ensure()
        seen = {entity_id}
        frontier = {entity_id}
        with self.connect() as connection:
            for _ in range(max(1, hops)):
                if not frontier:
                    break
                placeholders = ",".join("?" for _ in frontier)
                rows = connection.execute(f"SELECT source_id, target_id, relation FROM links WHERE source_id IN ({placeholders}) OR target_id IN ({placeholders})", list(frontier) * 2).fetchall()
                next_frontier = set()
                for row in rows:
                    other = row["target_id"] if row["source_id"] in frontier else row["source_id"]
                    if other not in seen:
                        seen.add(other)
                        next_frontier.add(other)
                frontier = next_frontier
            if not seen - {entity_id}:
                return []
            placeholders = ",".join("?" for _ in seen - {entity_id})
            rows = connection.execute(f"SELECT * FROM entities WHERE id IN ({placeholders})", list(seen - {entity_id})).fetchall()
            return [dict(row) for row in rows]


def relationship_values(metadata: dict[str, Any]):
    for key in ("area", "project", "blocks", "blocked_by", "related", "areas", "projects"):
        value = metadata.get(key)
        if value is None:
            continue
        values = value if isinstance(value, list) else [value]
        yield key, values


def fts_query(query: str) -> str:
    tokens = TOKEN_RE.findall(query)
    return " OR ".join(f'"{token.replace(chr(34), "")}"' for token in tokens) or '""'


def hashed_vector(text: str, dimensions: int = 128) -> tuple[list[float], list[str]]:
    tokens = [token.lower() for token in TOKEN_RE.findall(text)]
    counts = Counter(tokens)
    vector = [0.0] * dimensions
    for token, count in counts.items():
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        vector[index] += float(count)
    norm = sum(value * value for value in vector) ** 0.5
    if norm:
        vector = [value / norm for value in vector]
    return vector, list(counts)
