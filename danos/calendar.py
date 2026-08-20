"""Permission-aware local Calendar gateway.

The local provider is intentionally small: it gives the Planner a stable read
contract and keeps external writes behind an explicit approval flag.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from .storage import Vault, now_local


class CalendarGateway:
    def __init__(self, vault: Vault):
        self.vault = vault
        self.path = vault.root / "00_System" / "config" / "calendar.json"

    def read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, list) else payload.get("events", [])

    def write_event(self, *, title: str, start: str, end: str | None = None, duration_minutes: int = 60, description: str = "", location: str = "", attendees: list[str] | None = None, send_updates: str = "none", approved: bool = False, provider: str = "local") -> dict[str, Any]:
        if not approved:
            raise PermissionError("Calendar write requires explicit approval")
        if end is None:
            parsed = datetime.fromisoformat(start)
            from datetime import timedelta
            end = (parsed + timedelta(minutes=duration_minutes)).isoformat()
            estimate = True
        else:
            estimate = False
        event = {"event_id": uuid.uuid4().hex, "provider": provider, "title": title, "start": start, "end": end, "duration_is_estimate": estimate, "description": description, "location": location, "created": now_local()}
        events = self.read()
        events.append(event)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return event

    def update_event(self, event_id: str, *, title: str | None = None, start: str | None = None, end: str | None = None, description: str | None = None, location: str | None = None, approved: bool = False) -> dict[str, Any]:
        if not approved:
            raise PermissionError("Calendar update requires explicit approval")
        events = self.read()
        for event in events:
            if event.get("event_id") == event_id:
                for key, value in (("title", title), ("start", start), ("end", end), ("description", description), ("location", location)):
                    if value is not None:
                        event[key] = value
                event["updated"] = now_local()
                self.path.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return event
        raise KeyError(f"Calendar event not found: {event_id}")

    def link_ticket(self, ticket_id: str, event_id: str):
        events = {event.get("event_id"): event for event in self.read()}
        if event_id not in events:
            raise KeyError(f"Calendar event not found: {event_id}")
        event = events[event_id]
        return link_event_to_ticket(self.vault, ticket_id, event)


def link_event_to_ticket(vault: Vault, ticket_id: str, event: dict[str, Any]):
    ticket = vault.by_id(ticket_id)
    calendar = dict(ticket.metadata.get("calendar") or {})
    calendar.update(provider=event.get("provider", "local"), event_id=event.get("event_id"), start=event.get("start"), end=event.get("end"), duration_is_estimate=bool(event.get("duration_is_estimate")), sync_state="synced")
    return vault.update(ticket_id, {"calendar": calendar, "updated": now_local()}, action="link_calendar", reason="Link hard Calendar event").entity


def calendar_gateway(vault: Vault):
    """Return the configured local or Google provider."""
    from .google_calendar import GoogleCalendarGateway
    from .yaml_codec import loads
    config_path = vault.root / "00_System" / "config" / "config.yaml"
    config = loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    if config.get("calendar_provider") == "google":
        return GoogleCalendarGateway(vault, credentials_path=config.get("google_credentials_path"), token_path=config.get("google_token_path"), calendar_id=config.get("google_calendar_id", "primary"))
    return CalendarGateway(vault)
