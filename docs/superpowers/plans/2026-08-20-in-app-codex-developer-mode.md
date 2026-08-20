# In-App Codex Developer Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a privacy-preserving, reversible Developer Mode to the existing Personal OS Web UI so a user can select a marked component, describe a change in Russian, run a scoped local Codex session, inspect the patch, accept it on a development branch, or roll it back.

**Architecture:** Keep developer-tool state outside the Personal OS Vault under `.danos-dev/`; it is not a Ticket, Project, or Planner conversation. The browser inspector supplies explicit, sanitized component metadata to a FastAPI Developer API; `DeveloperSessionManager` starts Codex only from a dedicated Git worktree and only passes repository/UI implementation context. The existing Planner and Vault-facing API remain untouched.

**Tech Stack:** Python 3.11+, FastAPI/Pydantic, vanilla ES modules/CSS, local `codex exec`, Git worktrees, unittest, existing Personal OS Web UI.

## Global Constraints

- Do not change the Personal OS data model, Vault contract, GTD workflows, Planner behavior, retrieval, Calendar, or agent permissions.
- Do not read or send personal Vault content, live Ticket bodies, Calendar descriptions, names, Project content, or Knowledge Note content to Codex by default.
- Persist development sessions outside the Vault at `<repo>/.danos-dev/sessions/DEV-*.json` and make state/history human-reviewable.
- Codex may read the repository and write only in a session worktree; it must never edit the branch/worktree used by the running application directly.
- Never execute arbitrary sidebar shell text; backend commands are a fixed allowlist: `git`, `codex exec`, and the repository's test commands.
- Do not create, commit to, reset, or force-push the default branch. Accepted changes commit only to `dev/DEV-####` (or an approved non-default development branch).
- Developer Mode remains OFF by default and its preference stays in browser localStorage.
- UI copy and user instructions are Russian; APIs, source metadata, sessions, IDs, and internal contracts are English.

---

## Phase A audit note

The existing UI is a FastAPI-served vanilla JS application (`danos/static/app.js`) with no component framework or source metadata. It has a local `codex` CLI (`codex-cli 0.146.0`) but no coding-agent API/runtime abstraction. The current workspace is not a Git repository, so no base commit, branch safety, diff, worktree, accept, or targeted rollback boundary exists. The first execution task therefore requires explicit user authorization to initialize source control and create an initial baseline commit; without that authorization, Tasks 1–3 can be developed but a truthful `Send to Codex`/rollback workflow cannot be enabled.

## File structure

- `danos/developer_sessions.py` — session persistence, sanitized request construction, Git/worktree lifecycle, fixed Codex invocation, check execution, diff/accept/rollback operations.
- `danos/web.py` — developer request models and `/dev/sessions` routes; no Vault/Planner coupling.
- `danos/static/developer.js` — Developer Mode toggle, Ctrl+right-click component resolution, sanitized DOM summary, selection highlight/sidebar state, API calls and diff/history rendering.
- `danos/static/app.js` — add explicit `data-dev-*` markers to meaningful generated UI components and call the developer-mode initializer after each render.
- `danos/static/styles.css`, `danos/static/index.html` — sidebar layout, selection overlay/label and mode toggle.
- `tests/test_developer_sessions.py`, `tests/test_web.py` — session privacy, Git safety, API contract and static instrumentation coverage.
- `README.md`, `ARCHITECTURE.md` — local developer-mode setup, required Git initialization, permission boundary, worktree lifecycle and rollback semantics.

### Task 0: Establish the safe repository baseline

**Files:**
- Create: `.git/` metadata only after explicit user approval
- Create: `.gitignore` entries for `.danos-dev/` worktree runtime state where appropriate
- Test: shell verification commands

**Interfaces:**
- Produces an initial non-default branch, a recorded `base_commit`, and a repository root usable by `DeveloperSessionManager`.

- [ ] **Step 1: Confirm authority before changing version control state**

Ask the user: `The workspace is not a Git repository. May I run git init, create an initial baseline commit, and switch the application worktree to dev/ui-live?`

- [ ] **Step 2: Verify the current state before initialization**

Run: `git rev-parse --show-toplevel`

Expected: failure stating that this directory is not a Git repository.

- [ ] **Step 3: Initialize only after confirmation**

```bash
git init
git add -- . ':!PersonalOS/00_System/audit/events.jsonl' ':!PersonalOS/00_System/indexes/'
git commit -m "chore: establish personal os baseline"
git switch -c dev/ui-live
```

Add the generated/developer-state exclusions to `.gitignore`; do not place Vault personal content in the commit if it is not intended as application fixture data.

- [ ] **Step 4: Verify branch safety**

Run: `git branch --show-current && git status --short`

Expected: `dev/ui-live` and a clean working tree.

### Task 1: Add an explicit, privacy-safe frontend inspector

**Files:**
- Create: `danos/static/developer.js`
- Modify: `danos/static/app.js`, `danos/static/index.html`, `danos/static/styles.css`
- Test: `tests/test_web.py`

**Interfaces:**
- Produces `DeveloperInspector.init()`, `DeveloperInspector.refresh()`, and one selected context with `{component_name, component_path, source_file, route, parent_components, entity_context, dom_summary, css_classes, data_attributes}`.

- [ ] **Step 1: Write failing static/UI contract tests**

```python
def test_shell_loads_developer_inspector_and_marked_component(self):
    self.assertIn('/assets/developer.js', self.client.get('/').text)
    source = (Path(__file__).parents[1] / 'danos/static/app.js').read_text(encoding='utf-8')
    self.assertIn('data-dev-component="TodayTicketCard"', source)
```

- [ ] **Step 2: Run the test and verify failure**

Run: `python3 -m unittest tests.test_web.WebApiTest.test_shell_loads_developer_inspector_and_marked_component -v`

Expected: FAIL because the developer script and markers do not exist.

- [ ] **Step 3: Implement local-only selection behavior**

```js
window.addEventListener('contextmenu', event => {
  if (!state.enabled || !event.ctrlKey) return;
  event.preventDefault();
  select(event.target.closest('[data-dev-component]') || event.target);
});
window.addEventListener('keydown', event => {
  if (event.key === 'Escape') clearSelection();
  if (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === 'd') toggle();
});
```

Mark Page sections, Today groups/cards, Inbox Review wizard, Project cards/detail, Ticket detail and Review forms with explicit `data-dev-component`, `data-dev-source`, optional `data-dev-entity-kind`, and never embed live personal text in metadata. Derive `dom_summary` from tag/role/class/data attribute structure while replacing dynamic text with placeholders.

- [ ] **Step 4: Run static/UI tests**

Run: `node --check danos/static/app.js && node --check danos/static/developer.js && python3 -m unittest tests.test_web -v`

Expected: PASS; ordinary right-click remains unchanged while Developer Mode is off.

### Task 2: Persist developer sessions outside the Vault

**Files:**
- Create: `danos/developer_sessions.py`
- Test: `tests/test_developer_sessions.py`

**Interfaces:**
- Produces `DeveloperSessionManager(repo_root).create(request)`, `.get(session_id)`, `.list()`, `.append_message(session_id, instruction)`, `.diff(session_id)`, `.accept(session_id)`, `.rollback(session_id)`.
- Session JSON contains `id`, `status`, `created_at`, `updated_at`, `route`, `selected_component`, `ui_context`, `messages`, `branch`, `base_commit`, `worktree`, `changed_files`, `checks`, and `result`; it never contains Vault entity bodies.

- [ ] **Step 1: Write failing persistence/privacy tests**

```python
def test_created_session_is_outside_vault_and_sanitizes_dom(self):
    session = self.manager.create({"instruction": "Сделай badge компактнее", "ui_context": {"dom_summary": "<p>Иван</p>", "entity_context": {"ticket_id": "T-1"}}})
    self.assertTrue(session.path.is_relative_to(self.repo / '.danos-dev'))
    self.assertNotIn('Иван', session.data['ui_context']['dom_summary'])
    self.assertEqual(session.data['ui_context']['entity_context'], {"ticket_id": "[TICKET_ID]"})
```

- [ ] **Step 2: Run focused test and verify failure**

Run: `python3 -m unittest tests.test_developer_sessions.DeveloperSessionTest.test_created_session_is_outside_vault_and_sanitizes_dom -v`

Expected: FAIL because session manager is absent.

- [ ] **Step 3: Implement atomic JSON session writes and sanitizers**

Use `DEV-0001` monotonic IDs by scanning `.danos-dev/sessions`; atomic `os.replace` writes; allowlist context fields; redact `textContent`, values, URLs, and free-form body fields; retain only structural DOM tags/classes/`data-dev-*`; retain entity ID type placeholders, not raw IDs. Store a static system instruction that constrains Codex to the selected source and related stylesheet.

- [ ] **Step 4: Run session tests**

Run: `python3 -m unittest tests.test_developer_sessions -v`

Expected: PASS, and no file is written under `PersonalOS/`.

### Task 3: Expose Developer API and sidebar history

**Files:**
- Modify: `danos/web.py`, `danos/static/developer.js`, `danos/static/styles.css`
- Test: `tests/test_web.py`

**Interfaces:**
- Routes: `POST /dev/sessions`, `GET /dev/sessions`, `GET /dev/sessions/{id}`, `POST /dev/sessions/{id}/message`, `GET /dev/sessions/{id}/diff`, `POST /dev/sessions/{id}/run`, `POST /dev/sessions/{id}/accept`, `POST /dev/sessions/{id}/rollback`.

- [ ] **Step 1: Add API contract tests**

```python
def test_developer_request_keeps_personal_payload_out_of_session(self):
    response = self.client.post('/dev/sessions', json={
        'instruction': 'Сделай карточку компактнее',
        'ui_context': {'route': '#today', 'dom_summary': '<article>Private title</article>'},
    })
    self.assertEqual(response.status_code, 201)
    self.assertNotIn('Private title', response.json()['ui_context']['dom_summary'])
```

- [ ] **Step 2: Run focused API tests and verify failure**

Run: `python3 -m unittest tests.test_web.WebApiTest.test_developer_request_keeps_personal_payload_out_of_session -v`

Expected: FAIL because the `/dev/sessions` routes do not exist.

- [ ] **Step 3: Implement a collapsible sidebar with explicit states**

The sidebar is hidden when mode is off and contains component/source/route/parent chain, sanitized selected structure, a Russian textarea, Send/Clear controls, status, changed-file summary, diff, Keep, Rollback and clickable recent session history. Ctrl+Enter sends a new/follow-up message. No selection is valid: the route and structural page context are sent with free-form instruction.

- [ ] **Step 4: Run API/static tests**

Run: `python3 -m unittest tests.test_web -v && node --check danos/static/developer.js`

Expected: PASS with routes returning 403/409 rather than starting Codex without a safe Git development branch.

### Task 4: Execute Codex only in an isolated Git worktree

**Files:**
- Modify: `danos/developer_sessions.py`
- Test: `tests/test_developer_sessions.py`

**Interfaces:**
- Produces `run(session_id) -> DeveloperSession`, using `codex exec --sandbox workspace-write --cd <session-worktree> <sanitized prompt>`.

- [ ] **Step 1: Write Git guard and invocation tests using a temporary repository**

```python
def test_run_rejects_default_branch_and_never_uses_primary_worktree(self):
    session = self.manager.create({"instruction": "Измени CSS", "ui_context": {}})
    with self.assertRaises(PermissionError):
        self.manager.run(session.id)
```

- [ ] **Step 2: Run test and verify failure**

Run: `python3 -m unittest tests.test_developer_sessions.DeveloperSessionTest.test_run_rejects_default_branch_and_never_uses_primary_worktree -v`

Expected: FAIL because worktree safety is not implemented.

- [ ] **Step 3: Implement fixed safe execution lifecycle**

Require a Git repository and an active non-default branch (`dev/ui-live`). Record `HEAD` as base; create `<repo-parent>/.danos-worktrees/DEV-####` from `dev/DEV-####`; run only `codex exec --sandbox workspace-write --cd <worktree>` with the stored sanitized prompt; capture output; run only `python3 -m unittest discover -s tests -v` and `node --check danos/static/app.js`/`developer.js`; record stdout/stderr/check result. Reject missing Git, default branch, tracked personal Vault paths, unsafe worktree placement, Git clean failures or outside-repository source paths. Do not pass the Vault path to Codex.

- [ ] **Step 4: Run isolated-repository tests**

Run: `python3 -m unittest tests.test_developer_sessions -v`

Expected: PASS; tests use a fake runner and assert the generated command/working directory rather than calling a real model.

### Task 5: Diff, acceptance, rollback, and developer-mode documentation

**Files:**
- Modify: `danos/developer_sessions.py`, `README.md`, `ARCHITECTURE.md`
- Test: `tests/test_developer_sessions.py`, `tests/test_web.py`

**Interfaces:**
- `diff(session_id)` returns `git diff --numstat` plus textual diff in the session worktree.
- `accept(session_id)` commits only changed session worktree files to `dev/DEV-####` and marks accepted.
- `rollback(session_id)` removes only an unaccepted worktree/branch or resets it to the session base inside the disposable worktree, then marks rolled_back.

- [ ] **Step 1: Write lifecycle tests**

```python
def test_rollback_only_removes_its_own_unaccepted_worktree(self):
    session = self.manager.create({"instruction": "CSS", "ui_context": {}})
    self.manager.prepare_worktree(session.id)
    self.manager.rollback(session.id)
    self.assertEqual(self.manager.get(session.id).data['status'], 'rolled_back')
    self.assertTrue((self.repo / 'danos/static/app.js').exists())
```

- [ ] **Step 2: Run lifecycle test and verify failure**

Run: `python3 -m unittest tests.test_developer_sessions.DeveloperSessionTest.test_rollback_only_removes_its_own_unaccepted_worktree -v`

Expected: FAIL until lifecycle operations exist.

- [ ] **Step 3: Implement reversible state transitions**

`accept` first refuses failed/missing checks, creates exactly one commit with `dev-ui: DEV-#### <sanitized instruction summary>`, keeps it on the session branch, and records commit SHA; it does not merge. `rollback` is idempotent, refuses accepted sessions unless an explicit future revert workflow is added, deletes only the session branch/worktree after confirming their `DEV-####` names, and records no destructive command text from user input.

- [ ] **Step 4: Document setup and operational boundary**

Explain source-control prerequisite, developer-agent repository-only permissions, privacy/screenshot default-off, local hot reload expectation, preview/accept/rollback lifecycle, and that Planner is separate from Codex Developer.

- [ ] **Step 5: Run all checks**

Run: `node --check danos/static/app.js && node --check danos/static/developer.js && python3 -m unittest discover -s tests -v`

Expected: PASS; existing Planner/Vault/CLI tests remain green.

## Self-review

**Spec coverage:** Task 1 covers mode toggle, keyboard/mouse selection, meaningful component metadata, highlight and local preference. Tasks 2–3 cover non-Vault session persistence, free-form requests, sanitization, sidebar states/history and Developer API. Tasks 4–5 cover real local Codex invocation only after source inspection in a constrained worktree, checks, preview state, diffs, follow-up, acceptance and rollback. Global constraints enforce separation from Planner/Vault, safe commands, Git/default-branch protection and privacy.

**Known precondition:** The workspace currently has no Git repository. The requested safe worktree/accept/rollback and real Codex changes cannot be truthfully implemented until the user authorizes baseline Git initialization. This is intentionally not inferred.

**Placeholder scan and type consistency:** All routes, manager methods, file paths and state names are defined before their consumers; each task has an executable test/check sequence and no unspecified implementation step.
