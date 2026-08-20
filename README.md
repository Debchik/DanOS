# Personal Agent OS

A personal operating system built on Obsidian, GTD, and AI agents.

## Purpose

The system should provide one place where:

- all incoming thoughts and commitments are captured;
- life is divided into persistent `Areas`;
- `Projects` and `Tickets` live inside their corresponding Areas;
- each `Ticket` exists in exactly one Markdown file;
- GTD lists are views over entities, not duplicated storage;
- Calendar stores only hard time commitments;
- Planner Agent helps determine what needs attention now;
- Executor Agents work on delegated Tickets;
- Daily Review is performed every evening;
- Weekly Review is performed once per week;
- Obsidian acts as source of truth, human interface, and linked knowledge base;
- retrieval combines metadata, FTS, embeddings, and Obsidian graph links.

## Language model

System files are written in English to reduce prompt/token overhead.

User-facing Vault content is written in Russian by default.

See `LANGUAGE_POLICY.md`.

## Areas v1

1. `university` — user-facing title: `Университет`
2. `work` — `Работа`
3. `events` — `Встречи и события`
4. `hobbies` — `Хобби`
5. `side-hustle` — `Side Hustle`

Areas can be extended later without changing the architecture.

## Hierarchy

```text
Life
└── Area
    ├── Project
    │   └── Ticket
    └── Standalone Ticket
```

## Source of truth

Markdown + YAML inside the Vault is the canonical data source.

Dashboards, search indexes, embeddings, graph indexes, and caches are derived and must be rebuildable.

The external Calendar provider is the source of truth for an already-created calendar event. The linked Ticket stores only the event reference and synchronization metadata.

## Main loop

```text
Capture
  ↓
Inbox
  ↓
Clarify
  ↓
Area / Project / Ticket / Note / Someday / Trash
  ↓
Review
  ↓
Plan
  ↓
Execute / Delegate
  ↓
Reflect
```

## Key documents

- `SPEC.md` — product contract.
- `ARCHITECTURE.md` — Vault and system architecture.
- `DATA_MODEL.md` — entities, fields, and lifecycle.
- `AREA_CATALOG.md` — current Areas.
- `GTD_WORKFLOWS.md` — Inbox, GTD views, Daily/Weekly Review.
- `AGENTS.md` — agent roles and rules.
- `PERMISSIONS.md` — access and autonomy model.
- `RETRIEVAL_AND_KNOWLEDGE.md` — FTS, RAG, graph retrieval, LLM wiki.
- `INTEGRATIONS.md` — Calendar and future integrations.
- `DASHBOARDS.md` — Obsidian views.
- `IMPLEMENTATION_PLAN.md` — implementation order.
- `DECISIONS.md` — accepted decisions and deferred questions.
- `LANGUAGE_POLICY.md` — English system / Russian user-content contract.

## Local runtime

The repository includes a dependency-free Python CLI. Markdown/YAML files are
canonical; SQLite FTS/graph/vector tables and dashboards are rebuildable.

Install the package into the Python interpreter you use for running it:

```bash
/home/neukluzhiy/.local/opt/python-3.13.14/bin/python3 -m pip install --user --no-deps -e /home/neukluzhiy/Desktop/DanOS
```

Alternatively, run commands from the repository directory without installing:

```bash
cd /home/neukluzhiy/Desktop/DanOS
python3 -m danos.cli --help
```

Initialize a Vault and validate it:

```bash
python3 -m danos.cli --vault ./PersonalOS init
python3 -m danos.cli --vault ./PersonalOS validate
```

Typical deterministic Planner operations:

```bash
python3 -m danos.cli --vault ./PersonalOS inbox add "Нужно уточнить дату экзамена"
python3 -m danos.cli --vault ./PersonalOS project create "Подготовиться к экзамену" --area university --outcome "Сдать экзамен"
python3 -m danos.cli --vault ./PersonalOS ticket create "Составить план подготовки" --area university --project PRJ-0001
python3 -m danos.cli --vault ./PersonalOS ticket transition T-0001 --status in_progress
python3 -m danos.cli --vault ./PersonalOS priority explain T-0001
python3 -m danos.cli --vault ./PersonalOS review daily
python3 -m danos.cli --vault ./PersonalOS index rebuild
python3 -m danos.cli --vault ./PersonalOS search "подготовка" --neighbors
```

Calendar writes require `--approved`, and Executor roles must be explicitly
listed in a Ticket's `allowed_agent_roles`. Every canonical entity write is
atomic, audited in `00_System/audit/events.jsonl`, and refreshes indexes.

### Google Calendar

Google Calendar is an optional provider. Create a Google Cloud project, enable
the Google Calendar API, configure OAuth consent, create a **Desktop app** OAuth
client, and download its JSON credentials. Keep that file outside the Vault.

Install the provider dependencies:

```bash
python3 -m pip install -e '.[google-calendar]'
```

Configure and authorize the local Vault:

```bash
python3 -m danos.cli --vault ./PersonalOS calendar configure-google \
  --credentials ~/.config/danos/google-calendar/credentials.json \
  --token ~/.config/danos/google-calendar/token.json

python3 -m danos.cli --vault ./PersonalOS calendar auth
python3 -m danos.cli --vault ./PersonalOS calendar list
```

The first `auth` command opens a browser consent flow. The refresh token is
stored outside the Vault. Creating or updating an event always requires an
explicit `--approved` flag:

```bash
python3 -m danos.cli --vault ./PersonalOS calendar add \
  --title "Встреча" --start "2026-08-25T14:00:00+03:00" \
  --duration 60 --approved
```

Run the tests with:

```bash
python3 -m unittest discover -s tests -v
```

### Web UI

The local Web UI is the primary operational interface; the CLI remains a
power-user and agent control interface. Both use the same Vault-backed core.

```bash
python3 -m pip install -e '.[web]'
danos-web --vault ./PersonalOS
```

Open `http://127.0.0.1:8787`. The UI is Russian by default and supports Today,
raw capture, a resumable Inbox Review, Project monitoring, Daily/Weekly Review,
and scoped Planner recommendations. Markdown/YAML remains canonical; the Web
server adds no alternate task database. Calendar events are readable in Today;
Calendar writes still require explicit approved operations and are not
scheduled automatically by Planner.

### In-app Developer Mode

Developer Mode is a separate, local coding workflow — not the Planner Agent.
Press `Ctrl+Shift+D` or use the `Developer Mode` toggle, then `Ctrl` + right
click a marked component. The sidebar sends a sanitized structural component
description and your Russian instruction to a local `codex exec` session; it
does not send Vault text, Ticket bodies, Calendar details, names, or Knowledge
Note content.

Developer sessions are stored outside the Vault in `.danos-dev/`. A request
only runs from a clean non-default `dev/*` branch and edits a disposable
`dev/DEV-####` Git worktree. It runs the Python and JavaScript checks, starts a
preview backed by an empty disposable Vault, exposes a diff, and supports Keep
or Rollback. Keep creates a commit only on the session branch; it never merges
or pushes to `main` automatically.
