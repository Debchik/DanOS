# Personal Agent OS — Specification v1

## 1. Purpose

Personal Agent OS is a personal system for managing commitments, projects, knowledge, and attention.

It must be able to answer:

- What is going on in my life right now?
- What needs attention most urgently?
- What is overdue or becoming risky?
- Which Projects are stuck?
- What am I waiting for, and from whom?
- What should I do tomorrow?
- What can be delegated to an agent?
- What happened inside a specific Project?
- What related knowledge already exists in the Wiki?

## 2. Language

System instructions, schemas, contracts, and technical metadata use English.

User-facing content is Russian by default.

See `LANGUAGE_POLICY.md`.

## 3. Core entities

```text
Area
├── Project
│   └── Ticket
└── Standalone Ticket
```

Additional entities:

- Inbox Item
- Knowledge Note
- Daily Review
- Weekly Review
- Calendar Event reference
- Agent Worklog

### Area

A persistent sphere of responsibility with no natural completion point.

### Project

A finite outcome requiring multiple related actions.

### Ticket

A concrete action or manageable unit of work.

## 4. Areas v1

Canonical slugs:

- `university`
- `work`
- `events`
- `hobbies`
- `side-hustle`

Preferred user-facing Russian titles:

- Университет
- Работа
- Встречи и события
- Хобби
- Side Hustle

`hobbies` includes sports and other recurring or project-based interests.

## 5. Source of truth

Each Ticket exists in exactly one Markdown file.

Do not create copies of Tickets in Backlog, Waiting, Calendar, or other views.

Each Project has one `PROJECT.md`.

Each Area has one `AREA.md`.

Dashboards and GTD lists are derived from YAML metadata and indexes.

## 6. GTD views / nine-list model

The system supports these logical views:

1. Inbox
2. Backlog
3. Projects
4. Waiting
5. Calendar
6. Someday
7. Notes / Reference
8. Done
9. Trash / Cancelled

These are views, not duplicate storage locations.

## 7. Ticket lifecycle

Primary path:

```text
inbox
  ↓
queued
  ↓
in_progress
  ↓
done
```

Alternative states:

```text
queued / in_progress
├── waiting
├── deferred
└── cancelled
```

Statuses:

- `inbox`
- `queued`
- `in_progress`
- `waiting`
- `deferred`
- `done`
- `cancelled`

For `waiting`, both fields are required:

- `waiting_type`
- `waiting_for`

Allowed waiting types:

- `person`
- `event`
- `time`
- `agent`
- `external`

For `deferred`, `resume_after` is required.

## 8. Dynamic Attention

The system does not use a numeric attention score.

Planner classifies actionable Tickets using two independent dimensions:

- `urgent`
- `important`

This produces the Eisenhower matrix:

|                  | Important | Not important |
|------------------|-----------|---------------|
| **Urgent**       | Do / prioritize | Delegate or resolve quickly |
| **Not urgent**   | Plan and protect | Deprioritize / Someday / Cancel |

### Importance

A Ticket is `important` when completing or ignoring it can materially affect:

- an important Project outcome;
- an Area responsibility;
- a meaningful personal goal;
- a significant commitment;
- money, work, study, relationships, health, reputation, or another meaningful consequence.

Importance is contextual.

Planner should infer importance from the Ticket, its parent Project, Area, linked knowledge, previous Reviews, and explicit user priorities.

When uncertain, Planner should ask the user rather than silently treating the Ticket as important.

### Urgency

Urgency is determined by **when action needs to be taken**, not simply by the final deadline.

A Ticket is `urgent` when delaying meaningful action beyond the current planning horizon creates a significant risk of:

- missing a deadline;
- missing an event or opportunity;
- blocking another Ticket or Project;
- leaving insufficient time to complete the required work;
- failing to follow up with a person or external dependency in time;
- creating avoidable negative consequences.

Therefore, a distant deadline does not necessarily mean that a Ticket is not urgent.

Example:

> A Project is due in 30 days, but completing it requires approximately four weeks of preparation.

The first preparation Ticket may already be urgent today.

Planner should reason about:

```text
deadline
- remaining work
- dependencies
- expected waiting time
- preparation time
- uncertainty / safety buffer
= latest reasonable time to act
````

This does not need to be calculated as a strict mathematical formula.

The purpose is to estimate whether action should start now, soon, or can safely wait.

### Ticket priority metadata

Tickets should use:

```yaml
priority:
  urgent: false
  important: true
  urgency_reason:
  importance_reason:
```

Planner may update this classification during Daily or Weekly Review because urgency and importance can change over time.

### Priority ordering

Default ordering:

1. urgent + important
2. urgent + not important
3. not urgent + important
4. not urgent + not important

This ordering is only a default.

Planner may recommend a different order when context justifies it, but must explain why.

### User-facing behavior

When the user asks:

> "Что самое наболевшее?"

Planner should not return an opaque score.

It should return a short prioritized list with explicit reasoning.

Example:

```text
1. Подать документы — срочно и важно.
   Почему срочно: подача через 2 дня, завтра нужно получить справку.
   Почему важно: без этого нельзя продолжить участие в проекте.

2. Начать подготовку к экзамену — срочно и важно.
   Почему срочно: экзамен только через 3 недели, но объём подготовки
   требует начинать сейчас.

3. Ответить организатору мероприятия — срочно, но не очень важно.
   Почему срочно: ответ нужен сегодня.
   Почему неважно: отказ или задержка почти ни на что не повлияет.
```

## 9. Calendar policy

Calendar stores hard landscape only:

- meetings;
- university classes;
- events;
- performances/talks;
- appointments;
- travel;
- hard deadlines when useful;
- other commitments tied to a specific date/time.

Flexible tasks must not be time-blocked automatically.

### Approximate meeting duration

If the start time is known but the end is uncertain:

- save the exact start;
- use a reasonable estimated duration;
- set `duration_is_estimate: true`.

Planner must not assume the estimated end means the user is definitely free afterward.

## 10. Daily Review

Every evening:

1. process Inbox;
2. review open Tickets;
3. review Waiting;
4. reactivate deferred items whose time has come;
5. inspect tomorrow's Calendar;
6. detect urgent or blocked items;
7. produce a realistic plan for tomorrow;
8. save a Daily Review note.

Outcome:

- Inbox close to zero;
- new items classified;
- `Tomorrow Focus` defined;
- tomorrow's risks known.

## 11. Weekly Review

Once per week:

1. review completed work;
2. review every Area;
3. review every active Project;
4. detect Projects without actionable Tickets;
5. review Waiting;
6. review Someday;
7. clean Backlog;
8. inspect recent Calendar history;
9. inspect upcoming Calendar;
10. define next week's priorities.

Outcome:

- wins;
- stuck Projects;
- overdue waiting;
- risks;
- priorities by Area;
- next-week plan.

## 12. Planner Agent

Planner Agent is the Chief of Staff of the system.

It may:

- read permitted Vault content;
- read Calendar;
- help process Inbox;
- calculate attention;
- propose a plan;
- detect stuck Projects;
- identify delegation candidates;
- build context bundles for Executors;
- apply permitted Vault changes;
- perform external side effects only according to permission policy.

Required user interactions include:

- "Что самое наболевшее?"
- "Что сегодня важно?"
- "Что завтра?"
- "Что у меня зависло?"
- "Кого или чего я жду?"
- "Какие Projects без следующего действия?"
- "Разберём Inbox."
- "Проведи Daily Review."
- "Проведи Weekly Review."
- "Что можно передать агентам?"

Planner responses to the user are Russian by default.

## 13. Executor Agents

Minimum roles:

- Research Agent
- Coding Agent
- Writing Agent
- Admin Agent
- Knowledge Agent

Executor receives:

- the Ticket;
- minimum necessary context;
- allowed paths;
- tool allowlist;
- budget/constraints;
- expected output.

Executor returns:

- summary;
- artifacts/links;
- worklog;
- proposed next action;
- recommended status.

Executor does not receive the whole Vault by default.

## 14. Retrieval

Support four access paths:

1. exact lookup by ID;
2. metadata queries;
3. full-text search;
4. semantic search.

After primary retrieval, expand context using graph neighborhood:

- parent Area;
- parent Project;
- related Tickets;
- backlinks;
- wikilinks;
- related Knowledge Notes.

Then rerank before sending context to an agent.

## 15. Obsidian links

Links are part of the data model.

A Ticket should link to:

- Area;
- Project when applicable;
- related Tickets;
- relevant Knowledge Notes.

Project aggregates links to key materials and decisions.

Knowledge Notes may connect multiple Areas and Projects.

## 16. Permissions

Use a production-style security model:

- least privilege;
- RBAC;
- path scopes;
- tool allowlists;
- secret isolation;
- audit log;
- external write approvals;
- gradually increasing autonomy.

## 17. Definition of Done v1

v1 is complete when the user can:

1. capture an item into Inbox quickly;
2. process Inbox with Planner;
3. create Area/Project/Ticket;
4. see GTD views without file duplication;
5. transition Ticket states;
6. specify Waiting and who/what is awaited;
7. defer a Ticket until a date;
8. perform Daily Review;
9. perform Weekly Review;
10. ask "Что самое наболевшее?" and receive an explainable ranking;
11. read Calendar;
12. create/update Calendar events with required approval;
13. delegate a Ticket to an Executor;
14. return Executor output to the original Ticket;
15. run FTS + semantic + graph retrieval;
16. fully rebuild indexes from the Vault.
