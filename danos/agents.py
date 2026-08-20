"""Scoped Planner context and Executor worklog contracts."""

from __future__ import annotations

from typing import Any

from .indexes import Index
from .permissions import PermissionPolicy
from .storage import Vault, link_id, now_local, wikilink


class ContextBuilder:
    def __init__(self, vault: Vault, role: str = "planner"):
        self.vault = vault
        self.role = role
        self.policy = PermissionPolicy(vault.root)
        self.index = Index(vault)

    def build(self, ticket_id: str, query: str | None = None) -> dict[str, Any]:
        ticket = self.vault.by_id(ticket_id)
        if ticket.type != "ticket":
            raise ValueError(f"Not a Ticket: {ticket_id}")
        allowed_roles = ticket.metadata.get("allowed_agent_roles") or ["planner"]
        if self.role != "planner" and self.role not in allowed_roles:
            raise PermissionError(f"Role {self.role} is not allowed for Ticket {ticket_id}")
        entities = [ticket]
        project_id = link_id(ticket.metadata.get("project"))
        area_id = link_id(ticket.metadata.get("area"))
        for entity_id in (project_id, area_id):
            if entity_id:
                entities.append(self.vault.by_id(entity_id))
        for neighbor in self.index.neighbors(ticket_id, hops=1):
            try:
                entities.append(self.vault.by_id(neighbor["id"]))
            except KeyError:
                continue
        if query:
            for row in self.index.fts(query, limit=5):
                try:
                    entities.append(self.vault.by_id(row["id"]))
                except KeyError:
                    pass
        unique = {entity.id: entity for entity in entities}
        visible = [entity for entity in unique.values() if self.policy.allowed(entity.path.relative_to(self.vault.root), action="read", role=self.role, sensitivity=entity.metadata.get("sensitivity", "private"))]
        return {"ticket_id": ticket_id, "role": self.role, "allowed_paths": [str(entity.path.relative_to(self.vault.root)) for entity in visible], "entities": [{"id": entity.id, "type": entity.type, "title": entity.title, "metadata": entity.metadata, "body": entity.body} for entity in visible]}


class Executor:
    def __init__(self, vault: Vault, role: str):
        self.vault = vault
        self.role = role
        self.context_builder = ContextBuilder(vault, role=role)

    def record_result(self, ticket_id: str, *, result_status: str, summary: str, artifacts: list[str] | None = None, proposed_next_action: str = "", recommended_ticket_status: str = "in_progress", waiting_for: str | None = None) -> dict[str, Any]:
        if result_status not in {"success", "partial", "blocked", "failed"}:
            raise ValueError("Invalid executor result_status")
        if recommended_ticket_status not in {"in_progress", "waiting", "done"}:
            raise ValueError("Invalid recommended_ticket_status")
        ticket = self.vault.by_id(ticket_id)
        allowed_roles = ticket.metadata.get("allowed_agent_roles") or ["planner"]
        if self.role != "planner" and self.role not in allowed_roles:
            raise PermissionError(f"Role {self.role} is not allowed for Ticket {ticket_id}")
        context = self.context_builder.build(ticket_id)
        worklog_id = self.vault.next_id("agent-worklog")
        metadata = {"id": worklog_id, "type": "agent-worklog", "ticket": wikilink(ticket_id), "agent": self.role, "started": now_local(), "finished": now_local(), "result_status": result_status}
        body = "\n".join(["# Лог работы агента", "", "## Задача", f"[[{ticket_id}]] — {ticket.title}", "", "## Полученный контекст", f"В контекст включено сущностей: {len(context['entities'])}.", "", "## Действия", "", "## Результат", summary, "", "## Артефакты", *(f"- {artifact}" for artifact in (artifacts or [])), "", "## Предлагаемое следующее действие", proposed_next_action, "", "## Рекомендуемый статус тикета", recommended_ticket_status, ""])
        self.vault.write(metadata, body, action="agent_worklog", reason=f"Record {self.role} executor result")
        patch: dict[str, Any] = {"assignee": {"mode": "agent", "agent_role": self.role}, "updated": now_local()}
        if recommended_ticket_status == "waiting" and waiting_for:
            patch.update(status="waiting", waiting_type="agent", waiting_for=waiting_for)
        else:
            patch["status"] = recommended_ticket_status
        self.vault.update(ticket_id, patch, agent=self.role, action="executor_result", reason="Return executor result to original Ticket")
        return {"ticket_id": ticket_id, "result_status": result_status, "summary": summary, "artifacts": artifacts or [], "proposed_next_action": proposed_next_action, "recommended_ticket_status": recommended_ticket_status, "waiting_for": waiting_for, "worklog_id": worklog_id, "context_entity_ids": [entity["id"] for entity in context["entities"]]}
