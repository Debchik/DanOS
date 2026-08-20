"""Daily and Weekly Review workflows."""

from __future__ import annotations

from datetime import date, timedelta

from .entities import daily_review as make_daily, weekly_review as make_weekly
from .calendar import CalendarGateway
from .planner import Planner, parse_date
from .storage import Vault, link_id, now_local


class Reviews:
    def __init__(self, vault: Vault):
        self.vault = vault
        self.planner = Planner(vault)

    def daily(self, review_date: date | None = None, *, answers: dict | None = None):
        review_date = review_date or date.today()
        answers = answers or {}
        reactivated = []
        for entity in self.vault.entities():
            if entity.type == "ticket" and entity.metadata.get("status") == "deferred" and (resume_after := parse_date(entity.metadata.get("resume_after"))) and resume_after <= review_date:
                reactivated.append(self.planner.transition(entity.id, "queued", reason="Daily Review reactivated deferred Ticket"))
        inbox = self.planner.list_inbox()
        open_tickets = [entity for entity in self.vault.entities() if entity.type == "ticket" and entity.metadata.get("status") in {"queued", "in_progress", "waiting", "deferred"}]
        overdue = [entity for entity in open_tickets if (deadline := parse_date(entity.metadata.get("deadline"))) and deadline < review_date]
        waiting = self.planner.list_waiting()
        tomorrow = review_date + timedelta(days=1)
        focus = []
        for (urgent, important), items in self.planner.requiring_action_now().items():
            if urgent or important:
                focus.extend(entity for entity, _ in items)
        focus = focus[:3]
        tomorrow_events = [event for event in CalendarGateway(self.vault).read() if str(event.get("start", ""))[:10] == tomorrow.isoformat()]
        lines = [f"# Daily Review — {review_date.isoformat()}", "", "## Что сделано сегодня", "", "_Заполните завершённые результаты при необходимости._", "", "## Inbox", "", f"- осталось: {len(inbox)}", "", "## Открытые циклы", "", f"- в работе и очереди: {len(open_tickets)}", f"- ожидание: {len(waiting)}", f"- просрочено / под риском: {len(overdue)}", f"- реактивировано: {len(reactivated)}", "", "## Календарь на завтра", "", f"- Дата: {tomorrow.isoformat()}", *(f"- {event.get('title')} ({event.get('start')} — {event.get('end')})" for event in tomorrow_events), "- События загружаются через Calendar gateway.", "", "## Главный фокус на завтра", ""]
        selected_focus = answers.get("main_focus") or [entity.id for entity in focus]
        for index, entity_id in enumerate(selected_focus[:3], start=1):
            try:
                entity = self.vault.by_id(entity_id)
                lines.append(f"{index}. [[{entity.id}]] — {entity.title}")
            except KeyError:
                lines.append(f"{index}. {entity_id}")
        if not selected_focus:
            lines.append("1. Обработать Inbox и выбрать один реалистичный следующий результат.")
        lines += ["", "## Второстепенные задачи", *[f"- {item}" for item in answers.get("secondary_tasks", [])], "", "## Риски / ограничения", *[f"- {item}" for item in answers.get("risks", [])], *(f"- Просрочен [[{entity.id}]]: {entity.title}" for entity in overdue), "", "## Заметки", ""]
        metadata, body = make_daily(review_date, "\n".join(lines))
        try:
            self.vault.by_id(metadata["id"])
        except KeyError:
            return self.vault.write(metadata, body, action="daily_review", reason="Save Daily Review").entity
        return self.vault.update(metadata["id"], {"date": review_date.isoformat(), "updated": now_local()}, body=body, action="daily_review", reason="Update Daily Review").entity

    def weekly(self, review_date: date | None = None, *, answers: dict | None = None):
        review_date = review_date or date.today()
        answers = answers or {}
        entities = self.vault.entities()
        projects = [entity for entity in entities if entity.type == "project" and entity.metadata.get("status") in {"planned", "active", "waiting"}]
        stuck = self.planner.projects_without_next_action()
        waiting = self.planner.list_waiting()
        done = [entity for entity in entities if entity.metadata.get("status") in {"done", "completed"}]
        lines = [f"# Weekly Review — {review_date.isocalendar().year}-W{review_date.isocalendar().week:02d}", "", "## Что получилось", "", *(f"- [[{entity.id}]] — {entity.title}" for entity in done[-10:]), "", "## Что не сдвинулось", "", *(f"- [[{entity.id}]] — {entity.title}" for entity in stuck), "", "## Обзор Areas", ""]
        for area in sorted((entity for entity in entities if entity.type == "area"), key=lambda item: item.title):
            area_projects = [project for project in projects if link_id(project.metadata.get("area")) == area.id]
            lines.extend([f"### {area.title}", "", f"- активных Projects: {len(area_projects)}", ""])
        lines += ["## Зависшие проекты", "", *(f"- [[{entity.id}]] — {entity.title}" for entity in stuck), "", "## Проекты без следующего действия", "", *(f"- [[{entity.id}]]" for entity in stuck), "", "## Ожидание / follow-up", "", *(f"- [[{entity.id}]] — {entity.metadata.get('waiting_for')}" for entity in waiting), "", "## Someday", "", *(f"- [[{entity.id}]] — {entity.title}" for entity in entities if entity.metadata.get("status") == "deferred"), "", "## Фокус следующей недели", "", "1.", "2.", "3.", "", "## Риски", "", "## Что можно делегировать агентам", ""]
        metadata, body = make_weekly(review_date, "\n".join(lines))
        metadata["weekly_focus_projects"] = list(answers.get("weekly_focus_projects") or [])
        try:
            self.vault.by_id(metadata["id"])
        except KeyError:
            return self.vault.write(metadata, body, action="weekly_review", reason="Save Weekly Review").entity
        return self.vault.update(metadata["id"], {"week": metadata["week"], "weekly_focus_projects": metadata["weekly_focus_projects"], "updated": now_local()}, body=body, action="weekly_review", reason="Update Weekly Review").entity
