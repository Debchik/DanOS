"""Factories for canonical entity metadata and user-facing Russian bodies."""

from __future__ import annotations

from datetime import date
from typing import Any

from .storage import Vault, AREA_TITLES, now_local, today, wikilink


def area_metadata(slug: str, title: str | None = None) -> dict[str, Any]:
    return {"id": f"AREA-{slug.upper()}", "type": "area", "title": title or AREA_TITLES.get(slug, slug), "slug": slug, "status": "active", "created": today(), "updated": today(), "sensitivity": "private", "tags": ["area"]}


def project(vault: Vault, title: str, area: str, outcome: str, *, deadline: str | None = None, project_id: str | None = None) -> tuple[dict[str, Any], str]:
    project_id = project_id or vault.next_id("project")
    area_id = vault.area_id(area)
    metadata = {"id": project_id, "type": "project", "title": title, "area": wikilink(area_id), "status": "planned", "outcome": outcome, "priority": {"urgent": False, "important": False, "urgency_reason": None, "importance_reason": None}, "deadline": deadline, "created": now_local(), "updated": now_local(), "sensitivity": "private", "tags": ["project"]}
    body = f"# {title}\n\n## Результат\n\n{outcome}\n\n## Зачем\n\n## Критерий готовности\n\n- [ ] {outcome}\n\n## Контекст\n\n## Активные тикеты\n\n## Ожидание\n\n## База знаний\n\n## Решения\n\n## История работы\n"
    return metadata, body


def ticket(vault: Vault, title: str, area: str, *, project_id: str | None = None, status: str = "queued", deadline: str | None = None, next_action: str | None = None, ticket_id: str | None = None) -> tuple[dict[str, Any], str]:
    ticket_id = ticket_id or vault.next_id("ticket")
    area_id = vault.area_id(area)
    metadata = {"id": ticket_id, "type": "ticket", "title": title, "area": wikilink(area_id), "project": wikilink(project_id) if project_id else None, "status": status, "priority": {"urgent": False, "important": False, "urgency_reason": None, "importance_reason": None}, "deadline": deadline, "resume_after": None, "waiting_type": None, "waiting_for": None, "blocks": [], "blocked_by": [], "related": [], "assignee": {"mode": "human", "agent_role": None}, "calendar": {"provider": None, "event_id": None, "start": None, "end": None, "duration_is_estimate": False, "sync_state": "none"}, "sensitivity": "private", "allowed_agent_roles": ["planner"], "created": now_local(), "updated": now_local(), "started": None, "completed": None, "tags": ["ticket"]}
    body = f"# {title}\n\n## Следующее действие\n\n{next_action or title}\n\n## Контекст\n\n## Критерий готовности\n\n- [ ] {title}\n\n## Связанные знания\n\n## Результат агента\n\n## История работы\n"
    return metadata, body


def inbox(vault: Vault, raw_input: str, *, inbox_id: str | None = None) -> tuple[dict[str, Any], str]:
    inbox_id = inbox_id or vault.next_id("inbox")
    captured_at = now_local()
    return {
        "id": inbox_id,
        "type": "inbox",
        "created": captured_at,
        "captured_at": captured_at,
        "processed_at": None,
        "completed_at": None,
        "completed_before_review": False,
        "provenance": {},
        "sensitivity": "private",
        "tags": ["inbox"],
    }, raw_input.strip() + "\n"


def inbox_review_session(vault: Vault, *, current_item_id: str | None, item_ids: list[str]) -> tuple[dict[str, Any], str]:
    """Create the canonical, resumable Inbox Review session metadata."""
    return {
        "id": vault.next_id("inbox-review"),
        "type": "inbox-review",
        "status": "active",
        "started_at": now_local(),
        "completed_at": None,
        "items_total": len(item_ids),
        "items_processed": 0,
        "current_item_id": current_item_id,
        "item_ids": item_ids,
    }, "# Inbox Review\n\n_Состояние сессии создаётся интерфейсом и хранится в Vault._\n"


def knowledge(vault: Vault, title: str, body: str, *, provenance: dict[str, Any] | None = None) -> tuple[dict[str, Any], str]:
    note_id = vault.next_id("knowledge")
    metadata = {
        "id": note_id,
        "type": "knowledge",
        "title": title,
        "areas": [],
        "projects": [],
        "related": [],
        "source": "inbox-review",
        "created": now_local(),
        "updated": now_local(),
        "sensitivity": "private",
        "tags": ["knowledge"],
        "provenance": provenance or {},
    }
    return metadata, f"# {title}\n\n{body.strip()}\n"


def daily_review(review_date: date, body: str) -> tuple[dict[str, Any], str]:
    return {"id": f"REV-D-{review_date.isoformat()}", "type": "daily-review", "date": review_date.isoformat(), "created": now_local(), "tags": ["review/daily"]}, body


def weekly_review(review_date: date, body: str) -> tuple[dict[str, Any], str]:
    year, week, _ = review_date.isocalendar()
    return {"id": f"REV-W-{year}-W{week:02d}", "type": "weekly-review", "week": f"{year}-W{week:02d}", "created": now_local(), "tags": ["review/weekly"]}, body
