"""Local FastAPI adapter for the Vault-backed Personal OS services."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .developer_sessions import DeveloperSessionManager
from .services import PersonalOSService, entity_payload
from .storage import Vault


class CaptureRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


class InboxDecisionRequest(BaseModel):
    outcome: Literal["ticket", "project", "knowledge", "deferred", "cancelled", "waiting"]
    title: str | None = None
    area: str | None = None
    project: str | None = None
    project_outcome: str | None = None
    first_action: str | None = None
    next_action: str | None = None
    deadline: str | None = None
    resume_after: str | None = None
    waiting_type: str | None = None
    waiting_for: str | None = None


class PlannerRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20_000)
    entity_id: str | None = None
    query: str | None = None


class ReviewRequest(BaseModel):
    date: str | None = None
    main_focus: list[str] = []
    secondary_tasks: list[str] = []
    risks: list[str] = []
    weekly_focus_projects: list[str] = []


class DeveloperSessionRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=20_000)
    ui_context: dict[str, Any] = Field(default_factory=dict)


class DeveloperMessageRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=20_000)


def create_app(vault_path: str | Path = "PersonalOS") -> FastAPI:
    vault = Vault(vault_path)
    vault.initialize()
    service = PersonalOSService(vault)
    developer_sessions = DeveloperSessionManager(Path(__file__).resolve().parents[1])
    app = FastAPI(title="Personal OS", version="0.2.0", docs_url=None, redoc_url=None)
    app.state.developer_sessions = developer_sessions
    static_dir = Path(__file__).with_name("static")
    app.mount("/assets", StaticFiles(directory=static_dir), name="assets")

    def invoke(operation):
        try:
            return operation()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/", include_in_schema=False)
    def shell():
        return FileResponse(static_dir / "index.html")

    @app.get("/api/today")
    def today_view(on: str | None = None):
        return invoke(lambda: service.get_today_context(date.fromisoformat(on) if on else None))

    @app.get("/api/inbox")
    def list_inbox():
        return [entity_payload(entity) for entity in service.list_inbox()]

    @app.post("/api/inbox", status_code=201)
    def capture_inbox(request: CaptureRequest):
        return invoke(lambda: entity_payload(service.capture_inbox_item(request.text)))

    @app.post("/api/inbox/{inbox_id}/done")
    def mark_inbox_done(inbox_id: str):
        return invoke(lambda: entity_payload(service.mark_inbox_done(inbox_id)))

    @app.post("/api/inbox/{inbox_id}/process")
    def process_inbox(inbox_id: str, request: InboxDecisionRequest):
        return invoke(lambda: entity_payload(service.process_inbox_item(inbox_id, request.model_dump(exclude_none=True))))

    @app.get("/api/inbox-review")
    @app.post("/api/inbox-review")
    def inbox_review():
        return invoke(lambda: entity_payload(service.get_inbox_review()))

    @app.get("/api/projects")
    def projects(area: str | None = None, status: str | None = None, this_week: bool = False):
        return invoke(lambda: service.list_projects(area=area, status=status, this_week=this_week))

    @app.get("/api/projects/week")
    def week_projects(on: str | None = None):
        return invoke(lambda: service.get_this_week_projects(date.fromisoformat(on) if on else None))

    @app.get("/api/projects/{project_id}")
    def project_detail(project_id: str):
        return invoke(lambda: service.get_project_state(project_id))

    @app.get("/api/tickets/{ticket_id}")
    def ticket_detail(ticket_id: str):
        return invoke(lambda: service.get_ticket_state(ticket_id))

    @app.get("/api/areas")
    def areas():
        return [entity_payload(entity) for entity in vault.entities() if entity.type == "area"]

    @app.get("/api/knowledge")
    def knowledge():
        return [entity_payload(entity) for entity in vault.entities() if entity.type == "knowledge"]

    @app.get("/api/reviews/daily")
    def get_daily_review(on: str | None = None):
        entity = invoke(lambda: service.get_review("daily", _date_or_none(on)))
        return entity_payload(entity) if entity else None

    @app.post("/api/reviews/daily")
    def daily_review(request: ReviewRequest):
        return invoke(lambda: entity_payload(service.start_daily_review(_date_or_none(request.date), answers=request.model_dump(exclude_none=True))))

    @app.get("/api/reviews/weekly")
    def get_weekly_review(on: str | None = None):
        entity = invoke(lambda: service.get_review("weekly", _date_or_none(on)))
        return entity_payload(entity) if entity else None

    @app.post("/api/reviews/weekly")
    def weekly_review(request: ReviewRequest):
        return invoke(lambda: entity_payload(service.start_weekly_review(_date_or_none(request.date), answers=request.model_dump(exclude_none=True))))

    @app.post("/api/planner/query")
    def planner_query(request: PlannerRequest):
        scope = {"entity_id": request.entity_id, "query": request.query} if request.entity_id else None
        return invoke(lambda: service.ask_planner(request.message, scope))

    @app.get("/dev/sessions")
    def list_developer_sessions():
        return [session.data for session in developer_sessions.list()]

    @app.post("/dev/sessions", status_code=201)
    def create_developer_session(request: DeveloperSessionRequest):
        return invoke(lambda: developer_sessions.create(request.model_dump()).data)

    @app.get("/dev/sessions/{session_id}")
    def developer_session(session_id: str):
        return invoke(lambda: developer_sessions.get(session_id).data)

    @app.post("/dev/sessions/{session_id}/message")
    def developer_message(session_id: str, request: DeveloperMessageRequest):
        return invoke(lambda: developer_sessions.append_message(session_id, request.instruction).data)

    @app.post("/dev/sessions/{session_id}/run")
    def run_developer_session(session_id: str):
        return invoke(lambda: developer_sessions.run(session_id).data)

    @app.get("/dev/sessions/{session_id}/diff")
    def developer_diff(session_id: str):
        return invoke(lambda: developer_sessions.diff(session_id))

    @app.post("/dev/sessions/{session_id}/accept")
    def accept_developer_session(session_id: str):
        return invoke(lambda: developer_sessions.accept(session_id).data)

    @app.post("/dev/sessions/{session_id}/rollback")
    def rollback_developer_session(session_id: str):
        return invoke(lambda: developer_sessions.rollback(session_id).data)

    return app


def _date_or_none(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="danos-web", description="Personal OS Web UI")
    parser.add_argument("--vault", default="PersonalOS", help="Vault root")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8787, type=int)
    args = parser.parse_args(argv)
    import uvicorn
    uvicorn.run(create_app(args.vault), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
