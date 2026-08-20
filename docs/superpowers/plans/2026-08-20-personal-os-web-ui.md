# Personal OS Web UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a local-first Russian Web UI and API that use the existing Vault-backed Personal OS operations, making Today, capture, Inbox Review, Projects, Reviews, and contextual Planner assistance usable without the CLI.

**Architecture:** Preserve Markdown/YAML as the only canonical state. Extract a small application-service facade over the existing `Planner`, `Reviews`, `CalendarGateway`, `ContextBuilder`, `Vault`, audit log, and indexes; both the CLI and FastAPI routes call this facade. Serve a lightweight browser client from FastAPI, with only browser-local ephemeral UI state; Inbox Review sessions and every confirmed operation live in the Vault.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic, Uvicorn, vanilla ES modules/CSS, unittest, existing Markdown/YAML Vault and SQLite-derived indexes.

## Global Constraints

- Preserve Markdown/YAML in the Obsidian Vault as the canonical source of truth; do not add a task database.
- Preserve existing entity IDs, paths, statuses, and unknown YAML fields.
- Every canonical mutation must read the current file, validate its ID/schema, use `Vault` atomic writes, append an audit event, and refresh derived indexes.
- UI copy and persisted user-facing content are Russian; code, APIs, YAML keys, enums, schemas, IDs, and technical documentation are English.
- Planner makes recommendations and creates proposals only; confirmed writes use shared application services.
- Calendar reads are allowed; Calendar writes remain unavailable from v1 UI unless an explicit approved operation is added later.
- Do not schedule flexible Tickets automatically or expose secrets/permission-filtered entities in API responses.
- Keep the CLI available and migrate it to the shared services where behavior overlaps.

---

## Phase A audit note

The current CLI is thin but calls `Planner` directly for capture, CRUD, transitions, priority and project health, `Reviews` for review creation, and calendar/context components separately. `Vault.write`/`update` already provide atomic writes, audit records, index refresh, ID collision protection, and unknown-field preservation. The existing provider seam has no configured conversational LLM; therefore v1 Planner API must return deterministic Russian guidance and structured proposals, while keeping a provider interface seam for later streaming. Calendar events are already read through `calendar_gateway`; Ticket metadata carries event links. Existing reviews are generated canonical Markdown entities. There is no existing web/API dependency or review-session entity.

## File structure

- `danos/services.py` — shared read models and write operations for CLI/API: Today, capture, Inbox decisions, project state/activity/week relevance, review state, and deterministic Planner proposals.
- `danos/review_sessions.py` — canonical resumable Inbox Review session Markdown entity factory/read/write helpers.
- `danos/planner.py` — add only reusable project and contextual recommendation primitives required by services; retain CLI-compatible methods.
- `danos/entities.py` — minimally extend Inbox factory metadata and add review-session factory without changing existing entity contracts.
- `danos/ids.py` / `danos/validator.py` / `danos/storage.py` — recognize review-session IDs, validate lifecycle fields, and map session files under `04_Reviews/Inbox`.
- `danos/web.py` — FastAPI application factory, dependency wiring, request/response models, static file serving, and safe error translation.
- `danos/static/index.html`, `danos/static/app.js`, `danos/static/styles.css` — Russian single-page operational UI; all data and mutations go through the API.
- `danos/cli.py` — instantiate `PersonalOSService` for overlapping commands, preserving arguments/output.
- `pyproject.toml` — add optional `web` dependencies and `danos-web` entry point.
- `DATA_MODEL.md`, `ARCHITECTURE.md`, `README.md`, `templates/INBOX_ITEM.template.md` — document compatible Inbox provenance/completion metadata, Review Session, local server startup, and architecture boundary.
- `tests/test_services.py`, `tests/test_web.py`, `tests/test_danos.py` — service, schema/lifecycle, and route/UI-contract regression coverage.

### Task 1: Add Review Session and Inbox provenance to the canonical contract

**Files:**
- Modify: `danos/ids.py`, `danos/entities.py`, `danos/storage.py`, `danos/validator.py`
- Modify: `DATA_MODEL.md`, `templates/INBOX_ITEM.template.md`
- Create: `danos/review_sessions.py`
- Test: `tests/test_services.py`

**Interfaces:**
- Produces `InboxReviewSession`, `create_or_resume_session(vault)`, `advance_session(vault, session_id, inbox_id)`, and `complete_session(vault, session_id)`.
- Produces Inbox metadata keys `captured_at`, `processed_at`, `completed_at`, `completed_before_review`, and `provenance`.

- [ ] **Step 1: Write failing lifecycle tests**

```python
def test_inbox_review_session_persists_and_resumes(self):
    first = self.planner.create_inbox("Написать преподавателю")
    session = create_or_resume_session(self.vault)
    self.assertEqual(session.metadata["current_item_id"], first.id)
    self.assertEqual(create_or_resume_session(self.vault).id, session.id)

def test_completed_before_review_is_audited_and_not_in_inbox(self):
    item = self.planner.create_inbox("Позвонить")
    ticket = PersonalOSService(self.vault).mark_inbox_done(item.id)
    self.assertTrue(ticket.metadata["completed_before_review"])
    self.assertNotIn(item.id, {entity.id for entity in self.planner.list_inbox()})
```

- [ ] **Step 2: Run the focused tests and verify they fail**

Run: `python3 -m unittest tests.test_services -v`

Expected: import errors for `create_or_resume_session` and `PersonalOSService`.

- [ ] **Step 3: Implement canonical session storage and minimal metadata extensions**

```python
PREFIXES["inbox-review"] = "IR"

def inbox_review_session(vault, *, current_item_id=None):
    return {
        "id": vault.next_id("inbox-review"), "type": "inbox-review",
        "status": "active", "started_at": now_local(), "completed_at": None,
        "items_total": 0, "items_processed": 0, "current_item_id": current_item_id,
    }, "# Inbox Review\n"
```

Map `inbox-review` to `04_Reviews/Inbox/IR-*.md`; validate its ID, `active|completed` status, non-negative counts, and `current_item_id` when active. Preserve the Inbox body verbatim and treat unprocessed Inbox as only entities with `processed_at` unset.

- [ ] **Step 4: Run validation and lifecycle tests**

Run: `python3 -m unittest tests.test_services tests.test_danos -v`

Expected: all tests pass, including `validate_vault` after an active and completed session.

- [ ] **Step 5: Document the compatible extension**

Add the exact field semantics to `DATA_MODEL.md` and template, including that an item is never silently deleted and that `completed_before_review` is an historical fact.

### Task 2: Create a shared Personal OS application-service facade

**Files:**
- Create: `danos/services.py`
- Modify: `danos/planner.py`, `danos/reviews.py`, `danos/cli.py`
- Test: `tests/test_services.py`, `tests/test_danos.py`

**Interfaces:**
- Consumes: `Vault`, `Planner`, `Reviews`, `calendar_gateway`, `ContextBuilder`, `InboxReviewSession` helpers.
- Produces `PersonalOSService` with `get_today_context(on)`, `capture_inbox_item(text)`, `list_inbox()`, `process_inbox_item(inbox_id, decision)`, `mark_inbox_done(inbox_id)`, `get_project_state(project_id)`, `get_project_activity(project_id)`, `get_this_week_projects(on)`, `start_daily_review(on, answers)`, `start_weekly_review(on, answers)`, `build_planner_context(scope)`, and `ask_planner(message, scope)`.

- [ ] **Step 1: Write failing service tests for deterministic read models and confirmed writes**

```python
def test_today_exposes_due_resumed_waiting_and_priority_groups(self):
    payload = PersonalOSService(self.vault).get_today_context(date.today())
    self.assertEqual(set(payload), {"date", "calendar", "current_work", "focus", "inbox_count"})

def test_process_inbox_ticket_keeps_provenance(self):
    item = self.planner.create_inbox("Подать заявку")
    ticket = PersonalOSService(self.vault).process_inbox_item(
        item.id, {"outcome": "ticket", "area": "university", "title": "Подать заявку"}
    )
    self.assertEqual(ticket.metadata["provenance"]["inbox_id"], item.id)
```

- [ ] **Step 2: Run focused tests and verify failure**

Run: `python3 -m unittest tests.test_services.PersonalOSServiceTest -v`

Expected: FAIL because `PersonalOSService` does not exist.

- [ ] **Step 3: Implement the facade by composing existing core operations**

Use `Planner` rather than reproducing Ticket/Project factories or direct file writes. `get_today_context` selects only `in_progress`, overdue, resumed-today, urgent+important, planner-relevant actionable, and useful Waiting Tickets; it does not place flexible work in Calendar. `process_inbox_item` supports `ticket`, `project`, `knowledge`, `deferred`, `cancelled`, and `waiting`, requires user-supplied final decisions, records provenance, marks source Inbox processed, and advances the session atomically through `Vault` writes. Extend `Reviews` with an update-or-create operation that incorporates confirmed Russian answers without replacing existing review content.

- [ ] **Step 4: Convert existing CLI branches to the facade without changing CLI syntax**

```python
service = PersonalOSService(vault)
if args.command == "inbox" and args.action == "add":
    output(serialize_entity(service.capture_inbox_item(args.text)), args.as_json)
```

Keep specialized delegated-agent and Calendar write handling as-is, since their approval/permission contracts are already explicit.

- [ ] **Step 5: Run complete service and CLI regression tests**

Run: `python3 -m unittest discover -s tests -v`

Expected: PASS; existing CLI semantics, audit events, index rebuilds and validation remain intact.

### Task 3: Add project, audit, and Planner read models

**Files:**
- Modify: `danos/services.py`, `danos/planner.py`, `danos/audit.py`
- Test: `tests/test_services.py`

**Interfaces:**
- Produces project state with `progress`, `next_action`, `blockers`, `waiting`, `recent_activity`, and `expected_result`.
- Produces weekly relevance records with explicit `reasons: list[str]` and no numeric score.
- Produces deterministic Russian Planner response `{message, recommendation, reasons, proposals, context}`.

- [ ] **Step 1: Write failing project state and Planner context tests**

```python
def test_project_state_uses_explicit_ticket_progress_and_audit_timeline(self):
    state = PersonalOSService(self.vault).get_project_state(project.id)
    self.assertEqual(state["progress"], {"completed": 1, "total": 2, "kind": "tickets"})
    self.assertTrue(state["recent_activity"])

def test_this_week_reasons_are_explainable(self):
    projects = PersonalOSService(self.vault).get_this_week_projects(date.today())
    self.assertIn("upcoming_deadline", projects[0]["reasons"])
```

- [ ] **Step 2: Run test target and verify failure**

Run: `python3 -m unittest tests.test_services.ProjectStateTest -v`

Expected: FAIL because state/activity and weekly relevance are absent.

- [ ] **Step 3: Implement read-only derived models**

Parse append-only audit lines as the activity source and correlate by Project ID or child Ticket ID; never create another history file. Compute ticket-based progress only when the Project has Tickets; otherwise return `kind: qualitative` with the current/next stage inferred from explicit Project/Ticket state. Weekly relevance must append named reasons (`weekly_focus`, `upcoming_deadline`, `calendar_activity`, `selected_ticket`, `requires_follow_up`) and return only Projects with one or more reason. Build contextual Planner input using `ContextBuilder` for Tickets and permission-filtered Project/Area/related entities for all other scopes.

- [ ] **Step 4: Run focused tests**

Run: `python3 -m unittest tests.test_services.ProjectStateTest tests.test_services.PlannerTest -v`

Expected: PASS with no numeric attention or Project score.

### Task 4: Add the FastAPI application and stable JSON API

**Files:**
- Modify: `pyproject.toml`
- Create: `danos/web.py`
- Modify: `danos/__init__.py`
- Test: `tests/test_web.py`

**Interfaces:**
- Produces `create_app(vault_path: str | Path = "PersonalOS") -> FastAPI` and `main() -> None`.
- API routes: `GET /api/today`, `GET/POST /api/inbox`, `POST /api/inbox/{id}/done`, `POST /api/inbox/{id}/process`, `GET/POST /api/inbox-review`, `GET /api/projects`, `GET /api/projects/week`, `GET /api/projects/{id}`, `GET/POST /api/reviews/daily`, `GET/POST /api/reviews/weekly`, `POST /api/planner/query`.

- [ ] **Step 1: Add failing endpoint tests using an isolated Vault**

```python
def test_capture_and_today_share_canonical_vault(self):
    response = self.client.post("/api/inbox", json={"text": "Мысль"})
    self.assertEqual(response.status_code, 201)
    self.assertEqual(self.client.get("/api/today").json()["inbox_count"], 1)

def test_process_requires_user_final_decision(self):
    response = self.client.post(f"/api/inbox/{inbox_id}/process", json={"outcome": "ticket"})
    self.assertEqual(response.status_code, 422)
```

- [ ] **Step 2: Run endpoint tests and verify failure**

Run: `python3 -m unittest tests.test_web -v`

Expected: FAIL because the web application factory is unavailable.

- [ ] **Step 3: Implement API routes as thin service adapters**

Add the optional extra `web = ["fastapi>=0.115", "uvicorn>=0.30"]` and `danos-web = "danos.web:main"`. Use Pydantic request models to validate final decisions; map `KeyError` to 404, validation/domain errors to 422, permission errors to 403, and never return filesystem paths, provider credentials, or unfiltered entity content. Configure CORS only for local same-origin usage (no permissive wildcard policy).

- [ ] **Step 4: Run HTTP tests and the legacy suite**

Run: `python3 -m unittest tests.test_web -v && python3 -m unittest discover -s tests -v`

Expected: PASS; JSON responses are Russian-facing but retain English contract keys/enums.

### Task 5: Implement the web shell, Today, and global capture

**Files:**
- Create: `danos/static/index.html`, `danos/static/app.js`, `danos/static/styles.css`
- Modify: `danos/web.py`
- Test: `tests/test_web.py`

**Interfaces:**
- Consumes: routes from Task 4.
- Produces accessible navigation and views for `Today`, `Inbox`, `This Week`, `Projects`, `Reviews`, `Areas`, `Knowledge`, and minimal `Settings` placeholders only where routes are not yet backed by an operational view.

- [ ] **Step 1: Add HTTP/static shell tests**

```python
def test_web_shell_is_served_in_russian(self):
    page = self.client.get("/")
    self.assertEqual(page.status_code, 200)
    self.assertIn("Что у тебя появилось?", page.text)
    self.assertIn("Сегодня", page.text)
```

- [ ] **Step 2: Run shell test and verify failure**

Run: `python3 -m unittest tests.test_web.WebShellTest -v`

Expected: FAIL because static files are not mounted.

- [ ] **Step 3: Implement responsive app shell and Today renderer**

Use semantic HTML (`nav`, `main`, buttons, labelled inputs) and a single `fetchJson` helper. Render today’s events with start/end and “время окончания ориентировочное” when estimated; Current Work grouped as in-progress, urgent+important, relevant, overdue, resumed, Waiting; Daily focus; global Quick Capture actions `В Inbox` and `Обсудить с Planner`. The latter opens a proposal conversation without calling a mutation endpoint. Give all loading/error/empty states Russian text.

- [ ] **Step 4: Run static and API tests**

Run: `python3 -m unittest tests.test_web -v`

Expected: PASS, and manual `danos-web --vault ./PersonalOS` opens a usable Today screen.

### Task 6: Implement Inbox and the resumable conversational review wizard

**Files:**
- Modify: `danos/static/app.js`, `danos/static/styles.css`, `danos/services.py`, `danos/web.py`
- Test: `tests/test_services.py`, `tests/test_web.py`

**Interfaces:**
- Consumes Inbox/session routes and Planner query.
- Produces sequential UI states: identify, actionable, self-action, timing, single-action/project, next action, done; supports confirmation actions and review resumption.

- [ ] **Step 1: Add review API contract tests**

```python
def test_review_session_advances_after_confirmed_project_choice(self):
    session = self.client.post("/api/inbox-review").json()
    result = self.client.post(f"/api/inbox/{inbox_id}/process", json={
        "outcome": "project", "area": "work", "title": "Запустить отчёт", "project_outcome": "Отчёт отправлен"
    })
    self.assertEqual(result.status_code, 200)
    self.assertEqual(self.client.get("/api/inbox-review").json()["items_processed"], 1)
```

- [ ] **Step 2: Run the tests and verify failure**

Run: `python3 -m unittest tests.test_web.InboxReviewTest -v`

Expected: FAIL until the wizard-specific outcome validation and responses exist.

- [ ] **Step 3: Implement constrained GTD choices and explicit confirmations**

Display one item and one question per step, context on demand, plus `Спросить Planner`, `Показать контекст`, `Декомпозировать`, and `Найти связанное` at every step. Render Planner results as recommendations/proposals, with explicit action buttons that populate but do not submit the final decision. Implement `Уже сделано` as the dedicated `done` endpoint. Refresh session state after each confirmed decision; browser reload calls `GET /api/inbox-review` and resumes the current item.

- [ ] **Step 4: Run service, API, and full suite**

Run: `python3 -m unittest tests.test_services tests.test_web -v && python3 -m unittest discover -s tests -v`

Expected: PASS; raw wording/provenance and session state survive process restart.

### Task 7: Implement This Week, all Projects, and Project control center

**Files:**
- Modify: `danos/static/app.js`, `danos/static/styles.css`, `danos/web.py`, `danos/services.py`
- Test: `tests/test_services.py`, `tests/test_web.py`

**Interfaces:**
- Consumes project list/detail/week API models.
- Produces filterable Project cards, explicit weekly relevance, and a detail panel with progress/timeline/Planner context.

- [ ] **Step 1: Add project route contract tests**

```python
def test_project_detail_has_no_false_eta_or_hidden_score(self):
    payload = self.client.get(f"/api/projects/{project.id}").json()
    self.assertIn("expected_result", payload)
    self.assertNotIn("score", payload)
    self.assertEqual(payload["progress"]["kind"], "tickets")
```

- [ ] **Step 2: Run route tests and verify failure**

Run: `python3 -m unittest tests.test_web.ProjectRouteTest -v`

Expected: FAIL until the detailed renderer/read model is exposed.

- [ ] **Step 3: Implement project screens**

Render This Week only from explicit reasons; filter All Projects by Area, status, deadline and weekly relevance. Detail view has header (outcome, status, deadline, next action, blockers, Waiting), explicit ticket counts or qualitative stage, audit-backed timeline, recent actions and agent worklogs. Show cautious ETA as `likely_this_week|unknown` plus Russian confidence/reason; never show a fabricated exact date or opaque score. Each card/detail opens scoped Planner chat.

- [ ] **Step 4: Run full suite**

Run: `python3 -m unittest discover -s tests -v`

Expected: PASS with project detail derived only from canonical entities/audit/calendar.

### Task 8: Implement Daily and Weekly Review flows

**Files:**
- Modify: `danos/services.py`, `danos/reviews.py`, `danos/web.py`, `danos/static/app.js`, `danos/static/styles.css`
- Test: `tests/test_services.py`, `tests/test_web.py`, `tests/test_danos.py`

**Interfaces:**
- Consumes review endpoints and Planner context.
- Produces guided draft/confirm interactions that generate/update canonical Russian Daily/Weekly Review Markdown entities.

- [ ] **Step 1: Add review persistence tests**

```python
def test_daily_review_persists_user_selected_focus_in_russian(self):
    response = self.client.post("/api/reviews/daily", json={"main_focus": [ticket.id], "risks": ["Нет ответа"]})
    review = self.vault.by_id(f"REV-D-{date.today().isoformat()}")
    self.assertIn("Главный фокус", review.body)
    self.assertIn(ticket.id, review.body)
```

- [ ] **Step 2: Run review tests and verify failure**

Run: `python3 -m unittest tests.test_web.ReviewFlowTest -v`

Expected: FAIL because review answers are not applied through the shared service.

- [ ] **Step 3: Implement guided review UI and canonical write operations**

Daily flow presents Inbox cleanup, completed work, unfinished work, Waiting, risks, tomorrow’s Calendar, Eisenhower explanations, focus, secondary tasks and constraints. Weekly flow presents Areas, Projects, stuck/no-next-action, Waiting, Someday, past/upcoming Calendar, next-week projects/focus and delegation candidates. Planner can propose content in each step; only confirmation POST persists a Markdown review. Use week focus selections as an explicit source of This Week relevance.

- [ ] **Step 4: Run all review and regression tests**

Run: `python3 -m unittest tests.test_services tests.test_web tests.test_danos -v`

Expected: PASS; generated review files validate and the weekly focus updates This Week reasons.

### Task 9: Document, package, and manually verify the local-first UI

**Files:**
- Modify: `README.md`, `ARCHITECTURE.md`, `DATA_MODEL.md`, `pyproject.toml`
- Test: `tests/test_web.py`, `tests/test_danos.py`

**Interfaces:**
- Produces documented `pip install -e '.[web]'` and `danos-web --vault ./PersonalOS` startup path.

- [ ] **Step 1: Add packaging/startup smoke test**

```python
def test_create_app_does_not_read_outside_given_vault(self):
    app = create_app(self.temp.name)
    self.assertIsNotNone(app)
```

- [ ] **Step 2: Run smoke test and full test suite**

Run: `python3 -m unittest discover -s tests -v`

Expected: PASS.

- [ ] **Step 3: Update the documentation with exact operational boundaries**

Document that the Web UI and CLI call `PersonalOSService`, the Vault remains canonical, indexes are rebuildable, Inbox Review sessions are Vault files, and Calendar writes still require explicit approval and are not silently triggered by UI planning.

- [ ] **Step 4: Manually verify end-to-end using an isolated demo Vault**

Run: `python3 -m danos.cli --vault /tmp/danos-web-demo init && danos-web --vault /tmp/danos-web-demo`

Expected: opening the displayed localhost URL allows capture, Inbox Review resume, Project detail, and review creation; `python3 -m danos.cli --vault /tmp/danos-web-demo validate` reports `valid: True`.

## Self-review

**Spec coverage:** Tasks 1–2 preserve canonical data and shared CLI/core operations; Tasks 4–5 cover local API, navigation, Today, calendar read, priority and global capture; Task 6 covers both capture modes, the full GTD wizard, Planner assistance, resume and already-done history; Tasks 3 and 7 cover this-week relevance, filtering, control-center detail, timelines, progress and cautious ETA; Task 8 covers Daily/Weekly Review and weekly focus. Permission filtering and approval boundaries are global constraints and are enforced in the service/API adapter task.

**Placeholder scan:** No task leaves implementation or validation as an unspecified placeholder; each contains named files, interfaces, focused tests and commands.

**Type consistency:** `PersonalOSService` is introduced in Task 2 and is the only read/write facade consumed by Tasks 3–8; route names in Task 4 are the routes consumed by Tasks 5–8; Review Session type/ID is introduced before its use.
