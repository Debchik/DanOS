# Implementation Plan

## Phase 0 — Repository and Vault skeleton

Create:

- directory structure;
- schemas;
- templates;
- config;
- ID generator;
- validator.

Acceptance:

- Vault opens in Obsidian;
- all five Areas exist;
- templates work;
- schema validation runs with one command.

## Phase 1 — Core data model

Implement:

- Area;
- Project;
- Ticket;
- Inbox Item;
- Reviews;
- stable IDs;
- state transitions.

Acceptance:

- Ticket can move without losing ID;
- invalid waiting/deferred state is rejected;
- duplicate IDs are rejected.

## Phase 2 — GTD views

Implement:

- Inbox;
- Backlog;
- In Progress;
- Waiting;
- Projects;
- Someday;
- Done;
- Trash;
- Areas dashboard.

Acceptance:

- no view duplicates Ticket files;
- metadata changes automatically update views.

## Phase 3 — Planner primitives

Implement deterministic tools:

- list inbox;
- create ticket;
- create project;
- update ticket;
- transition ticket;
- list waiting;
- project health;
- classify ticket priority
- explain ticket priority
- find tickets requiring action now;
- find Projects without next action.

Business logic should exist as normal functions/CLI before LLM orchestration.

## Phase 4 — Daily / Weekly Review

Implement review workflows.

Acceptance:

- Daily Review creates a Russian user-facing note;
- Weekly Review covers every Area;
- Planner detects stuck Projects.

## Phase 5 — Calendar

Implement:

- read;
- event ↔ Ticket linking;
- create/update with approval;
- approximate duration.

Acceptance:

- Planner sees Calendar while planning;
- flexible tasks are never inserted automatically.

## Phase 6 — Retrieval v1

Implement:

- entity registry;
- metadata queries;
- FTS5;
- link graph.

Acceptance:

- exact lookup is fast;
- Project search can return related Tickets/Notes.

## Phase 7 — Semantic RAG

Add:

- embeddings;
- vector store;
- hybrid retrieval;
- graph expansion;
- reranking;
- provenance.

Acceptance:

- semantic query returns relevant entities;
- context includes useful one-hop neighbors;
- permission filtering occurs before prompt assembly.

## Phase 8 — Planner Agent

Connect Codex/LLM APIs through a provider abstraction.

Planner uses deterministic tools instead of editing arbitrary text directly.

Acceptance:

- Inbox review;
- "Что самое наболевшее?";
- tomorrow plan;
- stuck Projects;
- delegation suggestions.

## Phase 9 — Executor Agents

Start with:

- Research;
- Coding.

Then:

- Writing;
- Admin;
- Knowledge.

Acceptance:

- Executor only sees scoped context;
- result returns to original Ticket;
- worklog exists.

## Phase 10 — Security hardening

Implement:

- RBAC;
- scoped filesystem;
- tool permissions;
- secret manager;
- audit;
- autonomy levels.

## Phase 11 — UX improvements

Only after core stability:

- richer dashboards;
- Canvas;
- TUI;
- Telegram;
- voice;
- automation.

## Non-goals v1

Do not build immediately:

- complex autonomous swarm;
- autonomous Calendar rescheduling;
- heavyweight graph database without need;
- separate web frontend as source of truth;
- complex event-driven infrastructure;
- another task database duplicating Markdown.
