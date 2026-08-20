# Language Policy

## Goal

Reduce token usage and keep system instructions compact without changing the language of the user's personal workspace.

## Rule

Use **English for system-level content** and **Russian for user-facing personal content**.

### English

The following must be written in English:

- system specifications;
- architecture documents;
- agent instructions;
- schemas and validation rules;
- YAML field names;
- enum values;
- internal prompts;
- tool contracts;
- permission policies;
- retrieval/indexing configuration;
- implementation notes;
- audit metadata;
- code comments where practical.

### Russian

The following should be written in Russian by default:

- Ticket titles and bodies;
- Project titles and bodies;
- Area descriptions;
- Inbox items created from the user's input;
- Daily Review content;
- Weekly Review content;
- Knowledge Notes intended for the user;
- summaries shown to the user;
- questions asked during GTD review;
- Planner Agent conversational responses.

## Metadata language

Technical metadata remains English even inside Russian user files.

Example:

```yaml
---
id: T-0042
type: ticket
title: "Подготовить документы к собеседованию"
status: queued
importance: 4
waiting_type:
waiting_for:
deadline: 2026-08-27
---
```

## Mixed-language files

User entity files are intentionally mixed:

- YAML keys and enum values: English;
- human-readable content: Russian.

Example:

```markdown
---
id: PRJ-0012
type: project
status: active
area: "[[AREA-WORK]]"
---

# Подготовиться к техническому интервью

## Результат

Пройти техническое интервью и получить решение по позиции.

## Следующие действия

...
```

## Agent behavior

Agents must:

1. read system instructions in English;
2. preserve English metadata keys and enum values;
3. communicate with the user in Russian unless the user switches languages;
4. write new user-facing Vault content in Russian;
5. never translate entity IDs, YAML keys, enum values, file paths, or schema names;
6. preserve the original language of external source material when quoting it;
7. use Russian summaries around external English sources unless the user asks otherwise.
