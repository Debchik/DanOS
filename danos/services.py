"""Shared application operations used by the CLI and the human Web UI.

The service intentionally has no persistence of its own. Every confirmed
mutation delegates to the existing Vault-backed domain components.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

from .agents import ContextBuilder
from .calendar import calendar_gateway
from .entities import knowledge as make_knowledge
from .indexes import Index
from .planner import Planner, parse_date
from .review_sessions import advance_session, create_or_resume_session
from .reviews import Reviews
from .storage import Vault, link_id, now_local


OPEN_TICKET_STATUSES = {"queued", "in_progress", "waiting", "deferred"}


def entity_payload(entity) -> dict[str, Any]:
    return {
        "id": entity.id,
        "type": entity.type,
        "title": entity.title,
        "metadata": entity.metadata,
        "body": entity.body,
    }


class PersonalOSService:
    """Application facade shared by HTTP, CLI, and future integrations."""

    def __init__(self, vault: Vault):
        self.vault = vault
        self.planner = Planner(vault)
        self.reviews = Reviews(vault)
        self.index = Index(vault)

    def capture_inbox_item(self, text: str):
        if not text or not text.strip():
            raise ValueError("Inbox text is required")
        return self.planner.create_inbox(text)

    def list_inbox(self) -> list[Any]:
        return self.planner.list_inbox()

    def get_inbox_review(self):
        return create_or_resume_session(self.vault)

    def mark_inbox_done(self, inbox_id: str):
        item = self._inbox_item(inbox_id)
        return self.vault.update(
            item.id,
            {
                "processed_at": now_local(),
                "completed_at": now_local(),
                "completed_before_review": True,
                "processing_outcome": "done",
            },
            action="complete_inbox_before_review",
            reason="Completed before Inbox Review",
        ).entity

    def process_inbox_item(self, inbox_id: str, decision: dict[str, Any]):
        """Apply a user-confirmed GTD outcome while retaining the raw capture."""
        item = self._inbox_item(inbox_id)
        outcome = str(decision.get("outcome") or "")
        if outcome not in {"ticket", "project", "knowledge", "deferred", "cancelled", "waiting"}:
            raise ValueError("Unsupported Inbox outcome")
        title = str(decision.get("title") or item.body.strip().splitlines()[0]).strip()
        if not title:
            raise ValueError("Title is required")
        resulting = None
        provenance = {"inbox_id": item.id, "captured_at": item.metadata.get("captured_at") or item.metadata.get("created")}
        if outcome == "ticket":
            area = self._required(decision, "area")
            resulting = self.planner.create_ticket(title, area, decision.get("project"), next_action=decision.get("next_action"))
        elif outcome == "project":
            area = self._required(decision, "area")
            project_outcome = self._required(decision, "project_outcome")
            resulting = self.planner.create_project(title, area, project_outcome, decision.get("deadline"))
            first_action = str(decision.get("first_action") or "").strip()
            if first_action:
                ticket = self.planner.create_ticket(first_action, area, resulting.id, next_action=first_action)
                self.vault.update(ticket.id, {"provenance": provenance}, action="set_inbox_provenance", reason="Created from Inbox Item")
        elif outcome == "knowledge":
            metadata, body = make_knowledge(self.vault, title, item.body, provenance=provenance)
            resulting = self.vault.write(metadata, body, action="create_knowledge_from_inbox", reason="Process Inbox as reference").entity
        elif outcome in {"deferred", "waiting"}:
            area = self._required(decision, "area")
            resulting = self.planner.create_ticket(title, area)
            if outcome == "deferred":
                resulting = self.planner.transition(resulting.id, "deferred", resume_after=self._required(decision, "resume_after"), reason="Process Inbox as deferred")
            else:
                resulting = self.planner.transition(resulting.id, "waiting", waiting_type=self._required(decision, "waiting_type"), waiting_for=self._required(decision, "waiting_for"), reason="Process Inbox as Waiting")
        if resulting:
            resulting = self.vault.update(resulting.id, {"provenance": provenance}, action="set_inbox_provenance", reason="Created from Inbox Item").entity
        patch = {
            "processed_at": now_local(),
            "processing_outcome": outcome,
            "resulting_entity_id": resulting.id if resulting else None,
        }
        self.vault.update(item.id, patch, action="process_inbox", reason=f"Process Inbox as {outcome}")
        session = self._active_session_for(item.id)
        if session:
            advance_session(self.vault, session.id, item.id)
        return resulting or self.vault.by_id(item.id)

    def get_today_context(self, on: date | None = None) -> dict[str, Any]:
        on = on or date.today()
        entities = self.vault.entities()
        tickets = [entity for entity in entities if entity.type == "ticket" and entity.metadata.get("status") in OPEN_TICKET_STATUSES]
        groups = self.planner.requiring_action_now()
        current_work: dict[str, list[dict[str, Any]]] = {
            "in_progress": [], "urgent_important": [], "relevant": [], "overdue": [], "resumed": [], "waiting": []
        }
        for ticket in tickets:
            payload = self.ticket_payload(ticket)
            status = ticket.metadata.get("status")
            deadline = parse_date(ticket.metadata.get("deadline"))
            resume_after = parse_date(ticket.metadata.get("resume_after"))
            priority = self.planner.classify(ticket)
            if status == "in_progress":
                current_work["in_progress"].append(payload)
            if priority.urgent and priority.important:
                current_work["urgent_important"].append(payload)
            if deadline and deadline < on:
                current_work["overdue"].append(payload)
            if resume_after == on:
                current_work["resumed"].append(payload)
            if status == "waiting" and (priority.urgent or deadline and deadline <= on + timedelta(days=2)):
                current_work["waiting"].append(payload)
            if status == "queued" and (priority.important or deadline and deadline <= on + timedelta(days=7)):
                current_work["relevant"].append(payload)
        events = [event for event in calendar_gateway(self.vault).read() if str(event.get("start", ""))[:10] == on.isoformat()]
        review = next((entity for entity in entities if entity.type == "daily-review" and entity.metadata.get("date") in {on.isoformat(), (on - timedelta(days=1)).isoformat()}), None)
        return {
            "date": on.isoformat(),
            "calendar": sorted(events, key=lambda event: str(event.get("start", ""))),
            "current_work": current_work,
            "focus": {"review_id": review.id, "content": review.body} if review else None,
            "inbox_count": len(self.list_inbox()),
        }

    def ticket_payload(self, ticket) -> dict[str, Any]:
        priority = self.planner.classify(ticket)
        return {
            **entity_payload(ticket),
            "priority": priority.metadata(),
            "priority_label": self.priority_label(priority.urgent, priority.important),
        }

    def get_ticket_state(self, ticket_id: str) -> dict[str, Any]:
        ticket = self.vault.by_id(ticket_id)
        if ticket.type != "ticket":
            raise ValueError(f"Not a Ticket: {ticket_id}")
        payload = self.ticket_payload(ticket)
        project_id = link_id(ticket.metadata.get("project"))
        payload["project"] = entity_payload(self.vault.by_id(project_id)) if project_id else None
        payload["activity"] = self._entity_activity(ticket_id)
        return payload

    @staticmethod
    def priority_label(urgent: bool, important: bool) -> str:
        return {
            (True, True): "Срочно + важно",
            (True, False): "Срочно + не важно",
            (False, True): "Важно + не срочно",
            (False, False): "Не срочно + не важно",
        }[(urgent, important)]

    def get_project_state(self, project_id: str) -> dict[str, Any]:
        project = self.vault.by_id(project_id)
        if project.type != "project":
            raise ValueError(f"Not a Project: {project_id}")
        tickets = [entity for entity in self.vault.entities() if entity.type == "ticket" and link_id(entity.metadata.get("project")) == project_id]
        done = [ticket for ticket in tickets if ticket.metadata.get("status") == "done"]
        actionable = [ticket for ticket in tickets if ticket.metadata.get("status") in {"queued", "in_progress"}]
        waiting = [ticket for ticket in tickets if ticket.metadata.get("status") == "waiting"]
        blockers = [ticket for ticket in tickets if ticket.metadata.get("blocked_by")]
        progress = ({"kind": "tickets", "completed": len(done), "total": len(tickets)} if tickets else {"kind": "qualitative", "current_stage": project.metadata.get("status"), "next_milestone": None})
        return {
            **entity_payload(project),
            "tickets": [self.ticket_payload(ticket) for ticket in tickets],
            "progress": progress,
            "next_action": self.ticket_payload(actionable[0]) if actionable else None,
            "blockers": [self.ticket_payload(ticket) for ticket in blockers],
            "waiting": [self.ticket_payload(ticket) for ticket in waiting],
            "recent_activity": self.get_project_activity(project_id),
            "expected_result": self.expected_result(project, actionable, waiting),
        }

    def expected_result(self, project, actionable, waiting) -> dict[str, str]:
        if waiting and not actionable:
            return {"estimate": "unknown", "confidence": "low", "reason": "Есть внешняя зависимость в ожидании."}
        if actionable and len(actionable) <= 2:
            return {"estimate": "likely_this_week", "confidence": "medium", "reason": "Осталось немного доступных следующих действий."}
        return {"estimate": "unknown", "confidence": "low", "reason": "Недостаточно подтверждённых данных для оценки срока."}

    def get_project_activity(self, project_id: str) -> list[dict[str, Any]]:
        project_ticket_ids = {entity.id for entity in self.vault.entities() if entity.type == "ticket" and link_id(entity.metadata.get("project")) == project_id}
        return self._entity_activity(project_id, additional_ids=project_ticket_ids)

    def _entity_activity(self, entity_id: str, *, additional_ids: set[str] | None = None) -> list[dict[str, Any]]:
        path = self.vault.root / "00_System" / "audit" / "events.jsonl"
        if not path.exists():
            return []
        relevant_ids = (additional_ids or set()) | {entity_id}
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("entity_id") in relevant_ids:
                rows.append({key: event.get(key) for key in ("timestamp", "action", "entity_id", "agent", "reason")})
        return list(reversed(rows[-50:]))

    def get_this_week_projects(self, on: date | None = None) -> list[dict[str, Any]]:
        on = on or date.today()
        week_end = on + timedelta(days=6 - on.weekday())
        events = calendar_gateway(self.vault).read()
        selected = self._weekly_focus_ids(on)
        result = []
        for project in (entity for entity in self.vault.entities() if entity.type == "project" and entity.metadata.get("status") in {"planned", "active", "waiting"}):
            state = self.get_project_state(project.id)
            reasons = []
            deadline = parse_date(project.metadata.get("deadline"))
            if deadline and on <= deadline <= week_end:
                reasons.append("upcoming_deadline")
            if project.id in selected:
                reasons.append("weekly_focus")
            if state["next_action"]:
                ticket_deadline = parse_date(state["next_action"]["metadata"].get("deadline"))
                if ticket_deadline and on <= ticket_deadline <= week_end:
                    reasons.append("selected_ticket")
            if state["waiting"]:
                reasons.append("requires_follow_up")
            if any(link_id(ticket.metadata.get("project")) == project.id and str(ticket.metadata.get("calendar", {}).get("start") or "")[:10] >= on.isoformat() and str(ticket.metadata.get("calendar", {}).get("start") or "")[:10] <= week_end.isoformat() for ticket in self.vault.entities() if ticket.type == "ticket"):
                reasons.append("calendar_activity")
            if reasons:
                result.append({**state, "reasons": reasons})
        return result

    def list_projects(self, *, area: str | None = None, status: str | None = None, this_week: bool = False) -> list[dict[str, Any]]:
        weekly_ids = {project["id"] for project in self.get_this_week_projects()} if this_week else None
        result = []
        for project in (entity for entity in self.vault.entities() if entity.type == "project"):
            if area and link_id(project.metadata.get("area")) != self.vault.area_id(area):
                continue
            if status and project.metadata.get("status") != status:
                continue
            if weekly_ids is not None and project.id not in weekly_ids:
                continue
            result.append(self.get_project_state(project.id))
        return result

    def build_planner_context(self, scope: dict[str, Any] | None = None) -> dict[str, Any]:
        scope = scope or {}
        entity_id = scope.get("entity_id")
        if not entity_id:
            return {"entities": [], "scope": "today"}
        entity = self.vault.by_id(entity_id)
        if entity.type == "ticket":
            return ContextBuilder(self.vault, role="planner").build(entity_id, scope.get("query"))
        related = [entity]
        if entity.type == "project":
            related.extend(candidate for candidate in self.vault.entities() if link_id(candidate.metadata.get("project")) == entity.id)
            area_id = link_id(entity.metadata.get("area"))
            if area_id:
                related.append(self.vault.by_id(area_id))
        return {"scope": entity_id, "entities": [entity_payload(candidate) for candidate in related]}

    def ask_planner(self, message: str, scope: dict[str, Any] | None = None) -> dict[str, Any]:
        context = self.build_planner_context(scope)
        message_lower = message.lower()
        proposals = []
        reasons = []
        if "проект" in message_lower or "разб" in message_lower or "декомп" in message_lower:
            recommendation = "Похоже, мысль стоит уточнить и при необходимости разложить на первый следующий шаг."
            reasons.append("Для проекта нужен наблюдаемый результат и хотя бы один следующий тикет.")
            proposals.append({"kind": "decompose", "label": "Предложить декомпозицию"})
        elif "сроч" in message_lower:
            recommendation = "Срочность определяется моментом, когда нужно начать действие, а не только финальным сроком."
            reasons.append("Проверьте ближайший срок, блокировки и внешние ожидания.")
        else:
            recommendation = "Сначала выберите один реалистичный следующий шаг и подтвердите решение сами."
            reasons.append("Planner не меняет обязательства без явного подтверждения.")
        return {"message": message, "recommendation": recommendation, "reasons": reasons, "proposals": proposals, "context": context}

    def start_daily_review(self, on: date | None = None, answers: dict[str, Any] | None = None):
        return self.reviews.daily(on or date.today(), answers=answers or {})

    def start_weekly_review(self, on: date | None = None, answers: dict[str, Any] | None = None):
        return self.reviews.weekly(on or date.today(), answers=answers or {})

    def get_review(self, kind: str, on: date | None = None):
        on = on or date.today()
        if kind == "daily":
            entity_id = f"REV-D-{on.isoformat()}"
        elif kind == "weekly":
            year, week, _ = on.isocalendar()
            entity_id = f"REV-W-{year}-W{week:02d}"
        else:
            raise ValueError("Unknown review kind")
        try:
            return self.vault.by_id(entity_id)
        except KeyError:
            return None

    def _weekly_focus_ids(self, on: date) -> set[str]:
        year, week, _ = on.isocalendar()
        review_id = f"REV-W-{year}-W{week:02d}"
        try:
            review = self.vault.by_id(review_id)
        except KeyError:
            return set()
        return set(review.metadata.get("weekly_focus_projects") or [])

    def _inbox_item(self, inbox_id: str):
        item = self.vault.by_id(inbox_id)
        if item.type != "inbox":
            raise ValueError(f"Not an Inbox Item: {inbox_id}")
        if item.metadata.get("processed_at"):
            raise ValueError(f"Inbox Item already processed: {inbox_id}")
        return item

    def _active_session_for(self, inbox_id: str):
        sessions = [entity for entity in self.vault.entities() if entity.type == "inbox-review" and entity.metadata.get("status") == "active" and inbox_id in (entity.metadata.get("item_ids") or [])]
        return max(sessions, key=lambda entity: str(entity.metadata.get("started_at", "")), default=None)

    @staticmethod
    def _required(data: dict[str, Any], key: str) -> str:
        value = str(data.get(key) or "").strip()
        if not value:
            raise ValueError(f"{key} is required")
        return value
