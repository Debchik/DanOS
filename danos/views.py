"""Derived GTD views. They contain links and metadata, never Ticket copies."""

from __future__ import annotations

from .planner import Planner
from .storage import Vault, link_id


VIEW_SPECS = {
    "inbox": ("Inbox", lambda e: e.type == "inbox"),
    "backlog": ("Backlog", lambda e: e.type == "ticket" and e.metadata.get("status") == "queued"),
    "in-progress": ("In Progress", lambda e: e.type == "ticket" and e.metadata.get("status") == "in_progress"),
    "waiting": ("Waiting", lambda e: e.type == "ticket" and e.metadata.get("status") == "waiting"),
    "projects": ("Projects", lambda e: e.type == "project" and e.metadata.get("status") in {"planned", "active", "waiting"}),
    "someday": ("Someday", lambda e: e.type in {"ticket", "project"} and (e.metadata.get("status") == "deferred" or "someday" in (e.metadata.get("tags") or []))),
    "done": ("Done", lambda e: e.metadata.get("status") == "done" or e.metadata.get("status") == "completed"),
    "trash": ("Trash / Cancelled", lambda e: e.metadata.get("status") == "cancelled"),
    "notes": ("Notes / Reference", lambda e: e.type == "knowledge"),
}


class ViewBuilder:
    def __init__(self, vault: Vault):
        self.vault = vault

    def render(self, key: str) -> str:
        if key not in VIEW_SPECS:
            raise ValueError(f"Unknown view: {key}")
        title, predicate = VIEW_SPECS[key]
        entities = sorted((entity for entity in self.vault.entities() if predicate(entity)), key=lambda entity: (str(entity.metadata.get("area", "")), entity.title, entity.id))
        lines = [f"# {title}", "", "<!-- Derived view: canonical entity files remain the source of truth. -->", ""]
        if not entities:
            lines.append("_Пусто._")
        else:
            for entity in entities:
                metadata = entity.metadata
                status = metadata.get("status", "")
                extra = []
                if metadata.get("deadline"):
                    extra.append(f"срок: {metadata['deadline']}")
                if metadata.get("waiting_for"):
                    extra.append(f"ожидание: {metadata['waiting_for']}")
                suffix = f" — {status}" if status else ""
                if extra:
                    suffix += f" ({'; '.join(extra)})"
                lines.append(f"- [[{entity.id}]]{suffix}")
        return "\n".join(lines) + "\n"

    def render_areas(self) -> str:
        entities = self.vault.entities()
        areas = sorted((entity for entity in entities if entity.type == "area"), key=lambda entity: entity.title)
        lines = ["# Areas", "", "<!-- Derived view. -->", ""]
        for area in areas:
            area_id = area.id
            projects = [entity for entity in entities if entity.type == "project" and link_id(entity.metadata.get("area")) == area_id and entity.metadata.get("status") in {"planned", "active", "waiting"}]
            tickets = [entity for entity in entities if entity.type == "ticket" and link_id(entity.metadata.get("area")) == area_id]
            counts = {status: sum(ticket.metadata.get("status") == status for ticket in tickets) for status in ("queued", "in_progress", "waiting", "done")}
            lines.extend([f"## [[{area_id}]]", "", f"- Проектов: {len(projects)}", f"- Тикетов: {len(tickets)}", f"- Backlog: {counts['queued']}", f"- В работе: {counts['in_progress']}", f"- Ожидание: {counts['waiting']}", ""])
        return "\n".join(lines)

    def rebuild(self) -> int:
        directory = self.vault.root / "05_Dashboards"
        directory.mkdir(parents=True, exist_ok=True)
        count = 0
        for key in VIEW_SPECS:
            (directory / f"{key}.md").write_text(self.render(key), encoding="utf-8")
            count += 1
        (directory / "areas.md").write_text(self.render_areas(), encoding="utf-8")
        (directory / "home.md").write_text(self.home(), encoding="utf-8")
        return count + 2

    def home(self) -> str:
        planner = Planner(self.vault)
        groups = planner.requiring_action_now()
        open_tickets = [entity for entity in self.vault.entities() if entity.type == "ticket" and entity.metadata.get("status") in {"queued", "in_progress", "waiting"}]
        lines = ["# Home", "", "<!-- Derived dashboard. -->", "", f"- Inbox: {len(planner.list_inbox())}", f"- В работе: {sum(entity.metadata.get('status') == 'in_progress' for entity in open_tickets)}", f"- Ожидание: {len(planner.list_waiting())}", f"- Проекты без следующего действия: {len(planner.projects_without_next_action())}", "", "## Что требует внимания", ""]
        for key, label in [((True, True), "Срочно и важно"), ((True, False), "Срочно"), ((False, True), "Важно")]:
            lines.append(f"### {label}")
            for entity, _ in groups[key][:5]:
                lines.append(f"- [[{entity.id}]]")
            lines.append("")
        return "\n".join(lines)
