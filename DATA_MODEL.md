# Data Model

## 1. General rules

Every entity has:

- stable `id`;
- `type`;
- `title`;
- timestamps;
- links.

ID must not change when a file is renamed or moved.

Recommended prefixes:

- `AREA-*`
- `PRJ-*`
- `T-*`
- `NOTE-*`
- `REV-D-*`
- `REV-W-*`

Human-readable content is Russian by default. Metadata keys and enum values remain English.

## 2. Area

```yaml
---
id: AREA-HOBBIES
type: area
title: "Хобби"
slug: hobbies
status: active
created: 2026-08-20
updated: 2026-08-20
sensitivity: private
tags:
  - area
---
```

Area has no `done` state.

## 3. Project

```yaml
---
id: PRJ-0001
type: project
title: "Подготовиться к турниру"
area: "[[AREA-HOBBIES]]"
status: active
outcome: "Быть готовым к участию в турнире"
priority:
  urgent: false
  important: false
  urgency_reason:
  importance_reason:
deadline:
created: 2026-08-20
updated: 2026-08-20
sensitivity: private
tags:
  - project
---
```

Project statuses:

- `planned`
- `active`
- `waiting`
- `completed`
- `cancelled`
- `archived`

An active Project is considered healthy if it has at least one actionable Ticket, or it is explicitly `waiting`.

## 4. Ticket

```yaml
---
id: T-0001
type: ticket
title: "Забронировать корт"

area: "[[AREA-HOBBIES]]"
project: "[[PRJ-0001]]"

status: queued
importance: 3

deadline:
resume_after:

waiting_type:
waiting_for:

blocks: []
blocked_by: []
related: []

assignee:
  mode: human
  agent_role:

calendar:
  event_id:
  provider:
  start:
  end:
  duration_is_estimate: false
  sync_state: none

sensitivity: private
allowed_agent_roles:
  - planner

created: 2026-08-20T11:00:00+03:00
updated: 2026-08-20T11:00:00+03:00
started:
completed:

tags:
  - ticket
---
```

### Ticket status enum

```text
inbox
queued
in_progress
waiting
deferred
done
cancelled
```

### Waiting

If:

```yaml
status: waiting
```

required:

```yaml
waiting_type: person|event|time|agent|external
waiting_for: "..."
```

For `waiting_type: time`, `resume_after` is recommended.

### Deferred

For `deferred`, `resume_after` is required.

## 5. Inbox Item

Minimal structure:

```yaml
---
id: IN-0001
type: inbox
created: 2026-08-20T11:00:00+03:00
captured_at: 2026-08-20T11:00:00+03:00
processed_at:
completed_at:
completed_before_review: false
provenance: {}
---
```

Body contains the user's raw input in Russian unless the user writes in another language.

After clarification, the item becomes:

- Ticket;
- Project;
- Knowledge Note;
- Someday;
- Trash/Archive.

The original Inbox Item is retained. `processed_at` removes it from the
unprocessed Inbox view; `completed_before_review: true` records that the
captured thought was finished before formal clarification. `provenance` and
`resulting_entity_id` link a confirmed formalization back to its raw capture.

## 5.1 Inbox Review Session

```yaml
---
id: IR-0001
type: inbox-review
status: active
started_at: 2026-08-20T11:00:00+03:00
completed_at:
items_total: 17
items_processed: 7
current_item_id: IN-0044
item_ids:
  - IN-0044
---
```

An Inbox Review Session is a lightweight, canonical review-state entity. It
contains the snapshot of Inbox Items selected when review started, so closing a
browser cannot lose progress. It is stored under `04_Reviews/Inbox`; it does
not duplicate the Inbox Item bodies or create an alternate task model.

## 6. Knowledge Note

```yaml
---
id: NOTE-0001
type: knowledge
title: "Название"
areas: []
projects: []
related: []
source:
created:
updated:
sensitivity: private
tags:
  - knowledge
---
```

## 7. Daily Review

```yaml
---
id: REV-D-2026-08-20
type: daily-review
date: 2026-08-20
created:
tags:
  - review/daily
---
```

Body is Russian by default.

## 8. Weekly Review

```yaml
---
id: REV-W-2026-W34
type: weekly-review
week: 2026-W34
created:
tags:
  - review/weekly
---
```

Body is Russian by default.

## 9. Calendar relation

A Calendar event may be linked to:

- Ticket;
- Project;
- event context note.

Do not create a duplicate Ticket only for Calendar.

## 10. Someday

Prefer to model Someday through Ticket/Project state:

```yaml
status: deferred
resume_after:
tags:
  - someday
```

If there is no resume date, surface it during Weekly Review.

## 11. Trash

Cancelled commitments use:

```yaml
status: cancelled
```

Do not delete automatically. Preserve decision history.
