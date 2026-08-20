# Permissions and Autonomy

## 1. Goal

Use a production-style security model:

- least privilege;
- explicit scopes;
- separate roles;
- auditability;
- gradual autonomy.

## 2. Two independent dimensions

### Data access

What an agent may see.

### Action access

What an agent may do.

Do not merge these concepts.

## 3. Data scopes

Example:

```yaml
read_scopes:
  - 02_Areas/side-hustle/**
  - 03_Knowledge/Notes/public-for-agents/**
write_scopes:
  - 02_Areas/side-hustle/Projects/PRJ-001/**
```

Support:

- path scopes;
- entity scopes;
- field redaction.

## 4. Sensitivity levels

```text
public
internal
private
restricted
```

Personal entities default to `private`.

`restricted` requires an explicit grant.

## 5. Tool permissions

```yaml
tools:
  web_search: allow
  filesystem_read: scoped
  filesystem_write: scoped
  calendar_read: allow
  calendar_write: approval
  email_send: deny
  shell: approval
```

## 6. Autonomy levels

### L0 — Read Only

Analysis only.

### L1 — Vault Assisted

Agent proposes changes; write requires confirmation.

### L2 — Vault Autonomous

Agent may update permitted Markdown files.

External side effects still require approval.

### L3 — Scoped External Autonomy

Pre-approved external actions are allowed inside narrow scopes.

### L4 — Broad Autonomy

Broad autonomy, while audit and deny rules remain active.

Recommended initial level: L1 or narrowly scoped L2.

## 7. External side effects

Examples:

- create/update Calendar event;
- send message;
- send email;
- change external repository;
- purchase;
- publish;
- delete external data.

In v1: approval required.

## 8. Secrets

Do not store secrets in ordinary Markdown files.

Use:

- OS keyring;
- environment variables;
- secret manager;
- encrypted storage.

Vault may contain only secret identifiers if needed.

## 9. Audit

Every agent write logs:

```yaml
timestamp:
agent:
action:
entity_id:
file:
before_hash:
after_hash:
approval:
reason:
```

Audit log should be append-only.

## 10. Context isolation

Executors receive only a permission-filtered context bundle.

Filesystem access must still be restricted even if the model has a generic filesystem tool.

## 11. Policy configuration

Permissions must be configurable without rewriting prompts.
