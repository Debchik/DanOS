# Retrieval and Knowledge Architecture

## 1. Goal

Agents must navigate a growing Vault quickly and reliably.

Required retrieval modes:

- exact lookup;
- structured filters;
- FTS;
- embeddings;
- Obsidian graph context;
- reranking;
- permission-aware retrieval.

## 2. Indexes

### Entity registry

```text
ID → path → type → area → project → status
```

### FTS index

Recommended v1: SQLite FTS5.

Index:

- title;
- aliases;
- body;
- tags;
- Area;
- Project;
- status;
- people;
- key links.

### Vector index

Index semantic chunks.

Store metadata next to embeddings:

- entity ID;
- type;
- Area;
- Project;
- sensitivity;
- dates;
- chunk position.

### Graph index

Build from:

- wikilinks;
- explicit relationship fields;
- hierarchy.

## 3. Retrieval pipeline

```text
Query
 ↓
Intent extraction
 ↓
Structured filters
 ↓
Exact lookup
 ↓
FTS search ─────┐
                ├─ Merge
Vector search ──┘
 ↓
Graph expansion 1–2 hops
 ↓
Deduplicate
 ↓
Permission filter
 ↓
Rerank
 ↓
Context budget packing
```

## 4. Graph neighborhood

If a Ticket is retrieved, consider:

- parent Project;
- parent Area;
- blockers;
- related Tickets;
- directly linked Notes;
- recent Project worklogs.

If a Project is retrieved, consider:

- parent Area;
- active Tickets;
- recently completed Tickets;
- key Knowledge Notes;
- latest Review mentions.

## 5. Neighborhood over similarity-only retrieval

Semantic top-k is not sufficient.

Example:

A query about a competition may retrieve the Project.

Graph expansion should also add:

- deadline Ticket;
- rules note;
- related contacts;
- latest Weekly Review mention.

## 6. Chunking

Avoid over-fragmenting Tickets.

Recommended:

- short Ticket → one chunk;
- Project → overview + large sections;
- long Knowledge Note → heading-aware chunks.

## 7. Freshness

For operational queries, recent state gets higher weight.

For historical questions, increase weight of knowledge/history.

## 8. Provenance

Any answer grounded in the Vault should be able to reference the source entity/file.

## 9. Reindexing

Support:

- incremental update after write;
- full rebuild on command;
- rebuild after schema/index version changes.

## 10. Knowledge hygiene

Knowledge Agent should periodically detect:

- orphan notes;
- broken links;
- duplicates;
- stale summaries;
- notes without source/provenance;
- important Project results not yet captured in the Wiki.
