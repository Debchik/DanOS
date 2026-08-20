# Decisions

## Accepted

### D-001 — Obsidian

Obsidian is the main human-readable storage and interface.

### D-002 — Markdown source of truth

Entities are stored in Markdown + YAML.

### D-003 — Areas contain Projects and Tickets

Projects and Tickets physically live inside their Area.

### D-004 — Areas v1

- University
- Work
- Events
- Hobbies
- Side Hustle

### D-005 — Sport belongs to Hobbies

There is no separate Sport Area.

### D-006 — One Ticket, one file

A Ticket exists in exactly one Markdown file.

### D-007 — Views instead of duplication

GTD lists are views over metadata.

### D-008 — Ticket states

- inbox
- queued
- in_progress
- waiting
- deferred
- done
- cancelled

### D-009 — Waiting must explain dependency

Both type and concrete dependency are stored.

### D-010 — Contextual priority classification

Tickets are classified using two dimensions:

- urgent / not urgent;
- important / not important.

Urgency describes when meaningful action must begin, not only how close the final deadline is.

Planner determines both dimensions from the user's context and must explain its reasoning.

### D-011 — Calendar only for hard landscape

Flexible tasks are not time-blocked automatically.

### D-012 — Approximate meeting duration

Estimated end time is allowed with an explicit flag.

### D-013 — Reviews

Daily Review produces the next-day plan.

Weekly Review summarizes Areas/Projects and plans the next week.

### D-014 — Permission model

Least privilege with separate data/action scopes.

### D-015 — External autonomy

External side effects require confirmation at the start.

### D-016 — RAG

Use hybrid retrieval: metadata + FTS + vector + graph neighborhood.

### D-017 — Stable IDs

Entity identity does not depend on filename/path.

### D-018 — System language

System files, schemas, prompts, and technical contracts use English.

### D-019 — User-content language

User-facing Vault entities and Planner communication use Russian by default.

## Deferred, non-blocking questions

### Q-001 — Vector store

Choose a simple local option after Vault size is known.

### Q-002 — Obsidian plugin stack

Select after checking current compatibility.

### Q-003 — LLM provider

Use provider abstraction for Codex and other APIs.

### Q-004 — Agent runtime location

Local/container/remote must not affect the data model.

### Q-005 — Conversational UI

Start with chat/CLI + Obsidian. Add TUI/Telegram/voice later.

### Q-006 — Review automation

Start with manual execution, automate later.

### Q-007 — Sensitive-field taxonomy

Implement base `sensitivity` now; add field-level classification when real use requires it.
