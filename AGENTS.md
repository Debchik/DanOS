# AGENTS.md — Personal Agent OS

This file defines rules for Planner, Executor, and implementation agents working with the Vault or the codebase.

## 1. Language contract

Read and maintain system files in English.

Write user-facing entity content in Russian by default:

- Ticket title/body;
- Project title/body;
- Area content;
- Inbox content;
- Daily/Weekly Review;
- user-facing Knowledge Notes;
- Planner responses.

Keep YAML keys, enum values, schema names, IDs, and internal contracts in English.

See `LANGUAGE_POLICY.md`.

## 2. Core rule

Do not invent a second data model.

The Markdown/YAML contract in `DATA_MODEL.md` is canonical.

Do not duplicate Tickets.

## 3. Planner Agent

### Role

Chief of Staff for the user.

### May

- read permitted Areas;
- read metadata;
- perform retrieval;
- read Calendar;
- create proposals;
- edit permitted Vault content;
- run Daily/Weekly Review;
- build context bundles for Executors.

### Must not

- silently change user commitments;
- automatically move flexible tasks into Calendar;
- expose out-of-scope personal data to Executors;
- bypass permission policy.

## 4. Executor roles

### Research Agent

- research;
- comparison;
- synthesis;
- source collection.

### Coding Agent

- implementation;
- repositories;
- debugging;
- code changes.

### Writing Agent

- text drafting;
- documents;
- editing.

### Admin Agent

- organizational tasks;
- message preparation;
- permitted external-service operations.

### Knowledge Agent

- structuring results;
- linking;
- Knowledge Note maintenance;
- Wiki hygiene.

## 5. Context bundle

Executor does not receive the whole Vault.

Planner/Context Builder produces:

```text
Ticket
+ parent Project
+ parent Area summary
+ directly linked notes
+ retrieved relevant notes
+ graph neighbors
+ explicit user constraints
```

Then apply permission filtering.

## 6. Executor output contract

```yaml
ticket_id: T-XXXX
result_status: success|partial|blocked|failed
summary: "..."
artifacts: []
proposed_next_action: "..."
recommended_ticket_status: in_progress|waiting|done
waiting_for:
```

Human-readable fields should be Russian by default when written back into the user's Vault.

## 7. Agent write policy

Every write must:

1. read current file;
2. validate ID;
3. apply minimal diff;
4. preserve unknown fields;
5. validate schema;
6. write atomically;
7. append audit event;
8. refresh indexes.

## 8. IDs

Never use filename as the only identity key.

IDs survive rename/move.

## 9. Linking

When creating a Ticket:

- Area link is required;
- Project link is required only for a project Ticket;
- add relevant Knowledge links when useful.

Do not create meaningless graph links.

## 10. Retrieval

Do not rely only on embeddings.

Use:

1. exact/metadata;
2. FTS;
3. semantic;
4. graph expansion;
5. rerank.

## 11. Calendar

Planner may read Calendar.

At initial autonomy levels, external Calendar writes require approval.

Flexible Tickets must not be placed in Calendar without explicit user decision.

## 12. Security

Never:

- read forbidden scopes;
- send secrets into prompts;
- store credentials in ordinary Vault notes;
- elevate permissions;
- perform external side effects without policy check.

## 13. Implementation-agent rule

Build in this order:

1. storage/data contract;
2. views;
3. reviews;
4. Calendar;
5. retrieval;
6. agents;
7. automation.

Do not begin with complex orchestration.
