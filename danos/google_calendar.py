"""Google Calendar OAuth and provider adapter.

Credentials and refresh tokens deliberately live outside the Vault. The
adapter is optional so the local provider remains usable without Google
dependencies or credentials.
"""

from __future__ import annotations

import os
import stat
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .audit import append_event
from .storage import Vault
from .yaml_codec import dumps, loads


SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
DEFAULT_CONFIG_DIR = Path.home() / ".config" / "danos" / "google-calendar"


class GoogleCalendarGateway:
    def __init__(self, vault: Vault, *, credentials_path: str | Path | None = None, token_path: str | Path | None = None, calendar_id: str = "primary"):
        self.vault = vault
        self.credentials_path = Path(credentials_path or os.environ.get("DANOS_GOOGLE_CREDENTIALS", DEFAULT_CONFIG_DIR / "credentials.json")).expanduser()
        self.token_path = Path(token_path or os.environ.get("DANOS_GOOGLE_TOKEN", DEFAULT_CONFIG_DIR / "token.json")).expanduser()
        self.calendar_id = calendar_id

    def authorize(self) -> None:
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
        except ImportError as exc:
            raise RuntimeError("Google Calendar dependencies are missing. Install: python3 -m pip install -e '.[google-calendar]'") from exc
        if not self.credentials_path.exists():
            raise FileNotFoundError(f"Google OAuth credentials not found: {self.credentials_path}")
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        flow = InstalledAppFlow.from_client_secrets_file(str(self.credentials_path), SCOPES)
        credentials = flow.run_local_server(port=0)
        self.token_path.write_text(credentials.to_json(), encoding="utf-8")
        self.token_path.chmod(stat.S_IRUSR | stat.S_IWUSR)

    def service(self):
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
        except ImportError as exc:
            raise RuntimeError("Google Calendar dependencies are missing. Install: python3 -m pip install -e '.[google-calendar]'") from exc
        if not self.token_path.exists():
            raise PermissionError("Google Calendar is not authorized. Run: danos calendar auth")
        credentials = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            self.token_path.write_text(credentials.to_json(), encoding="utf-8")
            self.token_path.chmod(stat.S_IRUSR | stat.S_IWUSR)
        if not credentials.valid:
            raise PermissionError("Google Calendar token is invalid. Run: danos calendar auth")
        return build("calendar", "v3", credentials=credentials, cache_discovery=False)

    def read(self, *, time_min: str | None = None, time_max: str | None = None, max_results: int = 250) -> list[dict[str, Any]]:
        time_min = time_min or datetime.now(timezone.utc).isoformat()
        response = self.service().events().list(calendarId=self.calendar_id, timeMin=time_min, timeMax=time_max, maxResults=max_results, singleEvents=True, orderBy="startTime").execute()
        return [normalize_event(event, provider="google") for event in response.get("items", [])]

    def write_event(self, *, title: str, start: str, end: str | None = None, duration_minutes: int = 60, description: str = "", location: str = "", attendees: list[str] | None = None, send_updates: str = "none", approved: bool = False) -> dict[str, Any]:
        if not approved:
            raise PermissionError("Google Calendar write requires explicit approval")
        estimated = end is None
        if end is None:
            end = (datetime.fromisoformat(start) + timedelta(minutes=duration_minutes)).isoformat()
        event: dict[str, Any] = {"summary": title, "description": description, "location": location, "start": {"dateTime": start}, "end": {"dateTime": end}}
        if attendees:
            event["attendees"] = [{"email": email} for email in attendees]
        created = self.service().events().insert(calendarId=self.calendar_id, body=event, sendUpdates=send_updates).execute()
        result = normalize_event(created, provider="google")
        result["duration_is_estimate"] = estimated
        return result

    def update_event(self, event_id: str, *, title: str | None = None, start: str | None = None, end: str | None = None, description: str | None = None, location: str | None = None, approved: bool = False) -> dict[str, Any]:
        if not approved:
            raise PermissionError("Google Calendar update requires explicit approval")
        body: dict[str, Any] = {}
        for key, value in (("summary", title), ("description", description), ("location", location)):
            if value is not None:
                body[key] = value
        if start is not None:
            body["start"] = {"dateTime": start}
        if end is not None:
            body["end"] = {"dateTime": end}
        updated = self.service().events().patch(calendarId=self.calendar_id, eventId=event_id, body=body, sendUpdates="none").execute()
        return normalize_event(updated, provider="google")

    def link_ticket(self, ticket_id: str, event_id: str):
        event = self.service().events().get(calendarId=self.calendar_id, eventId=event_id).execute()
        from .calendar import link_event_to_ticket
        return link_event_to_ticket(self.vault, ticket_id, normalize_event(event, provider="google"))


def normalize_event(event: dict[str, Any], *, provider: str) -> dict[str, Any]:
    start_data = event.get("start", {})
    end_data = event.get("end", {})
    return {"event_id": event.get("id"), "provider": provider, "title": event.get("summary", ""), "start": start_data.get("dateTime", start_data.get("date")), "end": end_data.get("dateTime", end_data.get("date")), "duration_is_estimate": False, "description": event.get("description", ""), "location": event.get("location", ""), "html_link": event.get("htmlLink"), "attendees": [attendee.get("email") for attendee in event.get("attendees", []) if attendee.get("email")]}


def configure_google(vault: Vault, *, credentials_path: str | None = None, token_path: str | None = None, calendar_id: str = "primary") -> dict[str, Any]:
    config_path = vault.root / "00_System" / "config" / "config.yaml"
    before = config_path.read_text(encoding="utf-8") if config_path.exists() else ""
    config = loads(before) if before else {}
    config.update({"calendar_provider": "google", "google_calendar_id": calendar_id})
    if credentials_path:
        config["google_credentials_path"] = str(Path(credentials_path).expanduser())
    if token_path:
        config["google_token_path"] = str(Path(token_path).expanduser())
    after = dumps(config)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".config.", dir=config_path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(after)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, config_path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    append_event(vault.root, agent="user", action="configure_google_calendar", entity_id="CONFIG-CALENDAR", file=config_path, before=before, after=after, reason="Configure Google Calendar provider")
    return config
