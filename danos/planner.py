"""Deterministic Planner primitives used by CLI and future LLM adapters."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from .entities import area_metadata as make_area, inbox as make_inbox, project as make_project, ticket as make_ticket
from .indexes import Index
from .storage import Vault, link_id, now_local


OPEN_STATUSES = {"queued", "in_progress", "waiting", "deferred"}


@dataclass
class Priority:
    urgent: bool
    important: bool
    urgency_reason: str
    importance_reason: str

    def metadata(self) -> dict[str, Any]:
        return {"urgent": self.urgent, "important": self.important, "urgency_reason": self.urgency_reason, "importance_reason": self.importance_reason}


class Planner:
    def __init__(self, vault: Vault):
        self.vault = vault
        self.index = Index(vault)

    def list_inbox(self):
        return [entity for entity in self.vault.entities() if entity.type == "inbox" and not entity.metadata.get("processed_at")]

    def create_inbox(self, raw_input: str):
        metadata, body = make_inbox(self.vault, raw_input)
        return self.vault.write(metadata, body, action="create_inbox", reason="Capture raw input").entity

    def create_area(self, slug: str, title: str):
        if slug in {str(entity.metadata.get("slug")) for entity in self.vault.entities() if entity.type == "area"}:
            raise ValueError(f"Area already exists: {slug}")
        metadata = make_area(slug, title)
        body = f"# {title}\n\n## Назначение\n\n## Стандарты\n\n## Активные проекты\n\n## Отдельные тикеты\n\n## Ожидание\n\n## Заметки\n"
        return self.vault.write(metadata, body, action="create_area", reason="Create Area").entity

    def create_project(self, title: str, area: str, outcome: str, deadline: str | None = None):
        metadata, body = make_project(self.vault, title, area, outcome, deadline=deadline)
        return self.vault.write(metadata, body, action="create_project", reason="Create Project").entity

    def create_ticket(self, title: str, area: str, project_id: str | None = None, status: str = "queued", deadline: str | None = None, next_action: str | None = None):
        if project_id:
            project = self.vault.by_id(project_id)
            if project.type != "project":
                raise ValueError(f"Not a Project: {project_id}")
        metadata, body = make_ticket(self.vault, title, area, project_id=project_id, status=status, deadline=deadline, next_action=next_action)
        return self.vault.write(metadata, body, action="create_ticket", reason="Create Ticket").entity

    def transition(self, ticket_id: str, status: str, *, waiting_type: str | None = None, waiting_for: str | None = None, resume_after: str | None = None, reason: str = ""):
        entity = self.vault.by_id(ticket_id)
        if entity.type != "ticket":
            raise ValueError(f"Not a Ticket: {ticket_id}")
        if status not in {"inbox", "queued", "in_progress", "waiting", "deferred", "done", "cancelled"}:
            raise ValueError(f"Invalid Ticket status: {status}")
        patch: dict[str, Any] = {"status": status, "updated": now_local()}
        if status == "waiting":
            if waiting_type not in {"person", "event", "time", "agent", "external"} or not waiting_for:
                raise ValueError("waiting requires waiting_type and waiting_for")
            patch.update(waiting_type=waiting_type, waiting_for=waiting_for)
        elif status == "deferred":
            if not resume_after:
                raise ValueError("deferred requires resume_after")
            patch.update(resume_after=resume_after)
        else:
            patch.update(waiting_type=None, waiting_for=None)
        if status == "in_progress" and not entity.metadata.get("started"):
            patch["started"] = now_local()
        if status == "done":
            patch["completed"] = now_local()
        return self.vault.update(ticket_id, patch, action="transition_ticket", reason=reason or f"Transition to {status}").entity

    def update_ticket(self, ticket_id: str, **changes: Any):
        if "status" in changes and changes["status"] not in {"inbox", "queued", "in_progress", "waiting", "deferred", "done", "cancelled"}:
            raise ValueError(f"Invalid Ticket status: {changes['status']}")
        changes["updated"] = now_local()
        return self.vault.update(ticket_id, changes, action="update_ticket", reason="Update Ticket").entity

    def list_waiting(self):
        return [entity for entity in self.vault.entities() if entity.type == "ticket" and entity.metadata.get("status") == "waiting"]

    def classify(self, entity) -> Priority:
        metadata = entity.metadata
        deadline = parse_date(metadata.get("deadline"))
        today_date = date.today()
        status = metadata.get("status")
        project = self.vault.by_id(link_id(metadata.get("project"))) if metadata.get("project") else None
        project_deadline = parse_date(project.metadata.get("deadline")) if project else None
        effective_deadline = min_date(deadline, project_deadline)
        blocked = bool(metadata.get("blocked_by"))
        if status == "waiting":
            urgent = deadline is not None and deadline <= today_date + timedelta(days=2)
            urgency_reason = "Нужно проверить ожидание в ближайшие дни." if urgent else "Действие зависит от внешней стороны; нужен контроль ожидания."
        elif effective_deadline:
            days = (effective_deadline - today_date).days
            urgent = days <= 7
            urgency_reason = (f"Срок наступает через {max(0, days)} дн." if days >= 0 else f"Срок просрочен на {-days} дн.")
        elif blocked:
            urgent = True
            urgency_reason = "Этот тикет блокирует другую работу."
        else:
            urgent = False
            urgency_reason = "Ближайший срок или блокирующая зависимость не обнаружены."
        important = bool(project or metadata.get("tags") and any(tag in {"important", "commitment", "health", "study", "work"} for tag in metadata.get("tags", [])))
        if project and project.metadata.get("priority", {}).get("important") is True:
            important = True
        importance_reason = "Связан с конечным результатом Project или значимой Area." if important else "Контекст не показывает существенного последствия; классификация требует подтверждения."
        return Priority(urgent, important, urgency_reason, importance_reason)

    def classify_and_store(self, ticket_id: str) -> Priority:
        entity = self.vault.by_id(ticket_id)
        priority = self.classify(entity)
        self.vault.update(ticket_id, {"priority": priority.metadata(), "updated": now_local()}, action="classify_priority", reason="Recalculate contextual priority")
        return priority

    def explain(self, ticket_id: str) -> str:
        entity = self.vault.by_id(ticket_id)
        priority = self.classify(entity)
        urgency = "срочно" if priority.urgent else "не срочно"
        importance = "важно" if priority.important else "не очень важно"
        return f"{entity.title} — {urgency}, {importance}.\nПочему срочно: {priority.urgency_reason}\nПочему важно: {priority.importance_reason}"

    def requiring_action_now(self):
        groups = {(True, True): [], (True, False): [], (False, True): [], (False, False): []}
        for entity in self.vault.entities():
            if entity.type != "ticket" or entity.metadata.get("status") not in {"queued", "in_progress", "waiting"}:
                continue
            priority = self.classify(entity)
            groups[(priority.urgent, priority.important)].append((entity, priority))
        return groups

    def projects_without_next_action(self):
        tickets = [entity for entity in self.vault.entities() if entity.type == "ticket"]
        result = []
        for project in self.vault.entities():
            if project.type != "project" or project.metadata.get("status") not in {"planned", "active", "waiting"}:
                continue
            project_tickets = [ticket for ticket in tickets if link_id(ticket.metadata.get("project")) == project.id]
            actionable = [ticket for ticket in project_tickets if ticket.metadata.get("status") in {"queued", "in_progress"}]
            if project.metadata.get("status") != "waiting" and not actionable:
                result.append(project)
        return result

    def project_health(self, project_id: str) -> dict[str, Any]:
        project = self.vault.by_id(project_id)
        if project.type != "project":
            raise ValueError(f"Not a Project: {project_id}")
        tickets = [entity for entity in self.vault.entities() if entity.type == "ticket" and link_id(entity.metadata.get("project")) == project_id]
        actionable = [ticket for ticket in tickets if ticket.metadata.get("status") in {"queued", "in_progress"}]
        waiting = [ticket for ticket in tickets if ticket.metadata.get("status") == "waiting"]
        if project.metadata.get("status") == "waiting":
            health = "waiting"
        elif actionable:
            health = "healthy"
        else:
            health = "stuck"
        return {"project_id": project_id, "title": project.title, "status": project.metadata.get("status"), "health": health, "ticket_count": len(tickets), "actionable_count": len(actionable), "waiting_count": len(waiting), "next_action": actionable[0].title if actionable else None}


def parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def min_date(*values: date | None) -> date | None:
    valid = [value for value in values if value]
    return min(valid) if valid else None
