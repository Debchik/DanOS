# Architecture

## 1. High-level system

```text
                     User
          Web UI / Obsidian / CLI
                       │
                ┌──────▼──────┐
                │ Planner     │
                │ Agent       │
                └──────┬──────┘
                       │
        ┌──────────────┼───────────────┐
        │              │               │
 ┌──────▼──────┐ ┌─────▼──────┐ ┌──────▼─────────┐
 │ Obsidian    │ │ Calendar   │ │ Executor Agents│
 │ Vault       │ │            │ │                │
 └──────┬──────┘ └────────────┘ └──────┬─────────┘
        │                               │
        └──────────────┬────────────────┘
                       │
              ┌────────▼─────────┐
              │ Retrieval Layer  │
              │ FTS/Vector/Graph │
              └──────────────────┘
```

## 2. Storage model

Canonical:

- Markdown;
- YAML frontmatter;
- Obsidian wikilinks;
- attachments.

External canonical system:

- Calendar provider for already-created events.

Derived and rebuildable:

- FTS index;
- vector index;
- graph index;
- entity registry;
- dashboard caches.

## 3. Vault layout

```text
PersonalOS/
├── 00_System/
│   ├── config/
│   ├── schemas/
│   ├── prompts/
│   ├── policies/
│   ├── indexes/
│   └── audit/
├── 01_Inbox/
├── 02_Areas/
│   ├── university/
│   ├── work/
│   ├── events/
│   ├── hobbies/
│   └── side-hustle/
├── 03_Knowledge/
│   ├── Notes/
│   ├── People/
│   ├── Organizations/
│   └── Sources/
├── 04_Reviews/
│   ├── Daily/
│   ├── Weekly/
│   └── Inbox/
├── 05_Dashboards/
├── 06_Attachments/
└── 99_Archive/
```

## 4. Project layout

```text
02_Areas/<area>/Projects/<project-slug>/
├── PROJECT.md
├── Tickets/
│   ├── T-0001.md
│   └── T-0002.md
└── Files/
```

Standalone Ticket:

```text
02_Areas/<area>/Tickets/T-0003.md
```

## 5. Indexing

### Entity registry

```text
entity_id → file_path
```

### FTS

Recommended v1: SQLite FTS5.

Index:

- title;
- aliases;
- body;
- tags;
- status;
- Area;
- Project;
- people;
- links.

### Vector index

Create embeddings for:

- Tickets;
- Projects;
- Knowledge Notes;
- Review summaries.

Do not index technical templates unless necessary.

### Graph index

Nodes:

- Area
- Project
- Ticket
- Note
- Person
- Event

Edges:

- belongs_to
- links_to
- blocks
- blocked_by
- relates_to
- waiting_for
- mentioned_in

## 6. Retrieval flow

```text
User query
   ↓
Intent / filters
   ↓
Exact IDs + metadata
   ↓
FTS + semantic retrieval
   ↓
Merge
   ↓
Graph expansion
   ↓
Rerank
   ↓
Permission filtering
   ↓
Context bundle
```

Permission filtering must happen before content is sent to the target agent.

## 7. Write flow

```text
Agent proposes change
       ↓
Schema validation
       ↓
Permission check
       ↓
Approval check
       ↓
Atomic file update
       ↓
Audit log
       ↓
Re-index changed entities
```

## 8. UI philosophy

The local Web UI is the primary operational interface. Obsidian remains the
canonical editor, graph and power-user interface; the CLI remains the
agent/power-user control interface.

Web UI and CLI both call `PersonalOSService`, which composes the existing
Planner, Reviews, CalendarGateway, ContextBuilder and Vault components. It has
no database: every confirmed write uses `Vault` atomic writes, audit events and
index refreshes. Inbox Review sessions live in `04_Reviews/Inbox` and contain
only a cursor/snapshot, never duplicated Inbox bodies or Ticket state.

Developer Mode is intentionally outside that path. Its FastAPI Developer API
uses `DeveloperSessionManager`, which stores session metadata in
`.danos-dev/`, passes only sanitized UI implementation context to local Codex,
and writes application changes only in disposable Git worktrees. It has no
access to Vault entities, Planner context, Calendar data, or external tools.
An accepted session is a commit on `dev/DEV-####`; unaccepted sessions can be
removed with their worktree and branch without touching the running `dev/*`
branch or the default branch.

Optional layers:

- Obsidian Bases / Dataview;
- Canvas;
- graph view;
- local dashboard;
- chat;
- TUI;
- voice.

No UI may store an independent copy of Ticket state.
