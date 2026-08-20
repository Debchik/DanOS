# GTD Workflows

## 1. Capture

Goal: capture a thought with minimal friction.

Every new input initially goes to `01_Inbox/`.

Do not require during Capture:

- Area;
- Project;
- priority;
- deadline;
- detailed description.

## 2. Clarify / Inbox Review

Planner processes items one by one.

Conversation with the user is in Russian by default.

Decision flow:

```text
What is it?
↓
Does it require action?
├── no → Reference / Someday / Trash
└── yes
    ↓
    One step?
    ├── yes → Ticket
    └── no → Project + first Ticket
```

Then determine:

- Area;
- Project;
- deadline;
- hard Calendar commitment;
- waiting dependency;
- delegation possibility;
- next physical action.

## 3. Organize

### Inbox

Unprocessed items.

### Backlog

```text
status = queued
```

### In Progress

```text
status = in_progress
```

### Waiting

```text
status = waiting
```

### Calendar

Events from Calendar provider plus linked Tickets/Projects.

### Someday

`deferred` without a near `resume_after`, or tagged `someday`.

### Done

```text
status = done
```

### Trash

```text
status = cancelled
```

### Projects

Active and waiting Projects.

### Notes

Knowledge entities.

## 4. Daily Review

### A. Capture cleanup

- process Inbox;
- clarify recent commitments.

### B. Close the day

Planner shows:

- completed work;
- remaining in-progress work;
- overdue items;
- new Waiting items;
- stale/irrelevant items.

### C. Tomorrow landscape

Planner reads:

- Calendar;
- deadlines;
- `resume_after`;
- urgency and importance;
- deadlines and latest reasonable action time;
- dependencies and preparation required;
- active Projects.

### D. Tomorrow Focus

Produce:

- 1–3 main outcomes;
- secondary tasks;
- Calendar commitments;
- risks;
- waiting follow-ups.

Do not attempt minute-by-minute scheduling.

### E. Save Review

Create Daily Review note in Russian.

## 5. Weekly Review

### A. Get clear

- Inbox;
- loose notes;
- pending captures.

### B. Get current

For every Area:

- active Projects;
- queued Tickets;
- in progress;
- waiting;
- overdue;
- deferred.

For every Project:

- is the outcome still relevant?
- is there a next actionable Ticket?
- is the Project stuck?
- is the deadline realistic?

### C. Calendar review

Look back 7–14 days for new follow-up obligations.

Look ahead 7–14 days for preparation work.

### D. Waiting review

Check:

- who/what is awaited;
- how long it has been waiting;
- whether follow-up is needed;
- whether the event already happened;
- whether an agent finished work.

### E. Someday review

- activate;
- keep;
- cancel.

### F. Next week

Define:

- 1–3 weekly focuses;
- priority Projects;
- risks;
- important Events;
- delegation candidates.

## 6. "Что самое наболевшее?"

Planner first identifies:

1. urgent + important;
2. urgent + not important;
3. important + not urgent;
4. neither urgent nor important.

Within each group, Planner uses context such as:

- deadline;
- latest reasonable time to act;
- dependencies;
- waiting;
- Project blocking;
- Calendar proximity.

Planner must explain the classification instead of exposing a numeric score.
Answer in Russian and explain each result briefly.
