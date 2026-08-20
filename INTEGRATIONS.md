# Integrations

## 1. Calendar

Calendar is a required v1 integration.

### Read

Planner must read:

- upcoming events;
- start/end;
- title;
- description;
- location;
- attendees when permitted.

### Write

Initially:

1. Planner proposes the event;
2. user confirms;
3. gateway creates/updates it.

### Hard landscape

Calendar contains only:

- fixed-date/time events;
- commitments that should not be freely moved.

### Approximate duration

For a meeting with a fixed start and uncertain end:

```yaml
duration_is_estimate: true
```

Planner must treat the end as approximate.

### Ticket ↔ Calendar

```yaml
calendar:
  provider: google
  event_id: "..."
  start: ...
  end: ...
  duration_is_estimate: true
  sync_state: synced
```

## 2. Future integrations

Not required for v1:

- Telegram capture;
- email;
- GitHub;
- Slack;
- browser;
- voice input;
- mobile quick capture.

Every integration must go through a permission-aware tool gateway.

## 3. Sync rules

Store external IDs as references.

Do not copy the entire external object into YAML.

If an existing Calendar event conflicts with local cached time, Calendar provider wins.

## 4. Sync strategy

Allowed:

- periodic sync;
- sync during Review;
- sync on user query.

Start with sync-on-demand plus Daily Review.
