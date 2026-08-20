"""Command line interface for Personal Agent OS."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from typing import Any

from .agents import ContextBuilder, Executor
from .indexes import Index
from .planner import Planner
from .reviews import Reviews
from .services import PersonalOSService
from .storage import AREA_TITLES, Vault
from .validator import validate_vault
from .views import ViewBuilder


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="danos", description="Personal Agent OS")
    root.add_argument("--vault", default=".", help="Vault root")
    root.add_argument("--json", action="store_true", dest="as_json", help="Print machine-readable output")
    commands = root.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="Initialize the canonical Vault skeleton")
    commands.add_parser("validate", help="Validate all Markdown entities")
    index = commands.add_parser("index", help="Manage rebuildable indexes")
    index.add_argument("action", choices=["rebuild"])
    views = commands.add_parser("views", help="Rebuild derived GTD dashboards")
    views.add_argument("action", choices=["rebuild", "home"])

    inbox = commands.add_parser("inbox", help="Capture and list Inbox items")
    inbox.add_argument("action", choices=["add", "list"])
    inbox.add_argument("text", nargs="?")

    area = commands.add_parser("area", help="Create and list Areas")
    area.add_argument("action", choices=["list", "create"])
    area.add_argument("slug", nargs="?")
    area.add_argument("--title")

    project = commands.add_parser("project", help="Create and inspect Projects")
    project.add_argument("action", choices=["create", "health", "without-next-action"])
    project.add_argument("title", nargs="?")
    project.add_argument("--area")
    project.add_argument("--outcome")
    project.add_argument("--deadline")
    project.add_argument("--id", dest="project_id")

    ticket = commands.add_parser("ticket", help="Create, list, update and transition Tickets")
    ticket.add_argument("action", choices=["create", "list", "update", "transition", "waiting"])
    ticket.add_argument("title_or_id", nargs="?")
    ticket.add_argument("--area")
    ticket.add_argument("--project")
    ticket.add_argument("--status", default="queued")
    ticket.add_argument("--deadline")
    ticket.add_argument("--next-action")
    ticket.add_argument("--waiting-type")
    ticket.add_argument("--waiting-for")
    ticket.add_argument("--resume-after")
    ticket.add_argument("--reason", default="")

    priority = commands.add_parser("priority", help="Classify and explain contextual priority")
    priority.add_argument("first")
    priority.add_argument("second", nargs="?")
    attention = commands.add_parser("attention", help="List Tickets requiring attention now")
    attention.add_argument("action", choices=["now"])

    review = commands.add_parser("review", help="Create Daily or Weekly Review")
    review.add_argument("kind", choices=["daily", "weekly"])
    review.add_argument("--date", dest="review_date")

    calendar = commands.add_parser("calendar", help="Read or write hard Calendar events")
    calendar.add_argument("action", choices=["list", "add", "update", "link", "configure-google", "auth"])
    calendar.add_argument("value", nargs="?")
    calendar.add_argument("--title")
    calendar.add_argument("--start")
    calendar.add_argument("--end")
    calendar.add_argument("--duration", type=int, default=60)
    calendar.add_argument("--approved", action="store_true")
    calendar.add_argument("--credentials")
    calendar.add_argument("--token")
    calendar.add_argument("--calendar-id", default="primary")
    calendar.add_argument("--attendee", action="append", default=[])
    calendar.add_argument("--send-updates", choices=["none", "all", "externalOnly"], default="none")
    calendar.add_argument("--description", default="")
    calendar.add_argument("--location", default="")

    search = commands.add_parser("search", help="Hybrid retrieval")
    search.add_argument("query")
    search.add_argument("--mode", choices=["fts", "semantic", "hybrid"], default="hybrid")
    search.add_argument("--limit", type=int, default=20)
    search.add_argument("--neighbors", action="store_true")

    context = commands.add_parser("context", help="Build permission-filtered Executor context")
    context.add_argument("ticket_id")
    context.add_argument("--role", default="planner")
    context.add_argument("--query")

    delegate = commands.add_parser("delegate", help="Record a scoped Executor result")
    delegate.add_argument("ticket_id")
    delegate.add_argument("--role", required=True)
    delegate.add_argument("--summary", required=True)
    delegate.add_argument("--result-status", default="success", choices=["success", "partial", "blocked", "failed"])
    delegate.add_argument("--recommended-status", default="in_progress", choices=["in_progress", "waiting", "done"])
    delegate.add_argument("--next-action", default="")
    delegate.add_argument("--waiting-for")
    delegate.add_argument("--artifact", action="append", default=[])
    return root


def output(value: Any, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(value, ensure_ascii=False, indent=2, default=str))
    elif isinstance(value, str):
        print(value)
    elif isinstance(value, list):
        for item in value:
            print(format_item(item))
    elif isinstance(value, dict):
        for key, item in value.items():
            print(f"{key}: {format_item(item)}")
    else:
        print(value)


def format_item(item: Any) -> str:
    if hasattr(item, "id"):
        return f"{item.id} — {item.title}"
    if isinstance(item, dict):
        return json.dumps(item, ensure_ascii=False, default=str)
    return str(item)


def serialize_entity(entity) -> dict[str, Any]:
    return {"id": entity.id, "type": entity.type, "title": entity.title, "path": str(entity.path), "metadata": entity.metadata}


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    # Global switches are accepted both before and after a subcommand, which
    # is convenient for shell use and keeps the CLI forgiving.
    json_flag = "--json" in raw_argv
    raw_argv = [value for value in raw_argv if value != "--json"]
    args = parser().parse_args(raw_argv)
    args.as_json = json_flag or getattr(args, "as_json", False)
    vault = Vault(args.vault)
    if args.command == "init":
        vault.initialize()
        output({"vault": str(vault.root), "areas": list(AREA_TITLES)}, args.as_json)
        return 0
    if args.command == "validate":
        report = validate_vault(vault)
        value = {"valid": report.valid, "errors": report.errors, "warnings": report.warnings}
        output(value, args.as_json)
        return 0 if report.valid else 1
    if args.command == "index":
        count = Index(vault).rebuild()
        output({"indexed_entities": count}, args.as_json)
        return 0
    if args.command == "views":
        builder = ViewBuilder(vault)
        if args.action == "home":
            output(builder.home(), args.as_json)
        else:
            output({"views": builder.rebuild()}, args.as_json)
        return 0

    planner = Planner(vault)
    service = PersonalOSService(vault)
    if args.command == "inbox":
        if args.action == "add":
            if not args.text:
                raise SystemExit("inbox add requires text")
            output(serialize_entity(service.capture_inbox_item(args.text)), args.as_json)
        else:
            output([serialize_entity(entity) for entity in service.list_inbox()], args.as_json)
        return 0
    if args.command == "area":
        if args.action == "create":
            if not args.slug or not args.title:
                raise SystemExit("area create requires SLUG and --title")
            output(serialize_entity(planner.create_area(args.slug, args.title)), args.as_json)
        else:
            output([serialize_entity(entity) for entity in vault.entities() if entity.type == "area"], args.as_json)
        return 0
    if args.command == "project":
        if args.action == "create":
            if not args.title or not args.area or not args.outcome:
                raise SystemExit("project create requires title, --area and --outcome")
            output(serialize_entity(planner.create_project(args.title, args.area, args.outcome, args.deadline)), args.as_json)
        elif args.action == "health":
            if not args.project_id:
                raise SystemExit("project health requires --id")
            output(planner.project_health(args.project_id), args.as_json)
        else:
            output([serialize_entity(entity) for entity in planner.projects_without_next_action()], args.as_json)
        return 0
    if args.command == "ticket":
        if args.action == "create":
            if not args.title_or_id or not args.area:
                raise SystemExit("ticket create requires title and --area")
            output(serialize_entity(planner.create_ticket(args.title_or_id, args.area, args.project, args.status, args.deadline, args.next_action)), args.as_json)
        elif args.action == "list":
            output([serialize_entity(entity) for entity in vault.entities() if entity.type == "ticket"], args.as_json)
        elif args.action == "waiting":
            output([serialize_entity(entity) for entity in planner.list_waiting()], args.as_json)
        elif args.action == "transition":
            if not args.title_or_id:
                raise SystemExit("ticket transition requires Ticket ID")
            output(serialize_entity(planner.transition(args.title_or_id, args.status, waiting_type=args.waiting_type, waiting_for=args.waiting_for, resume_after=args.resume_after, reason=args.reason)), args.as_json)
        else:
            if not args.title_or_id:
                raise SystemExit("ticket update requires Ticket ID")
            changes = {}
            for field in ("deadline", "resume_after", "waiting_type", "waiting_for"):
                value = getattr(args, field)
                if value is not None:
                    changes[field] = value
            output(serialize_entity(planner.update_ticket(args.title_or_id, **changes)), args.as_json)
        return 0
    if args.command == "priority":
        if args.first in {"classify", "explain"}:
            action, ticket_id = args.first, args.second
        else:
            ticket_id, action = args.first, args.second
        if not ticket_id or action not in {"classify", "explain"}:
            raise SystemExit("priority requires ACTION and Ticket ID")
        if action == "explain":
            output(planner.explain(ticket_id), args.as_json)
        else:
            output(planner.classify_and_store(ticket_id).metadata(), args.as_json)
        return 0
    if args.command == "attention":
        groups = planner.requiring_action_now()
        value = {"urgent_important": [serialize_entity(entity) for entity, _ in groups[(True, True)]], "urgent_not_important": [serialize_entity(entity) for entity, _ in groups[(True, False)]], "important_not_urgent": [serialize_entity(entity) for entity, _ in groups[(False, True)]], "neither": [serialize_entity(entity) for entity, _ in groups[(False, False)]]}
        output(value, args.as_json)
        return 0
    if args.command == "review":
        when = date.fromisoformat(args.review_date) if args.review_date else date.today()
        entity = service.start_daily_review(when) if args.kind == "daily" else service.start_weekly_review(when)
        output(serialize_entity(entity), args.as_json)
        return 0
    if args.command == "calendar":
        from .calendar import calendar_gateway
        from .google_calendar import GoogleCalendarGateway, configure_google
        gateway = calendar_gateway(vault)
        if args.action == "configure-google":
            output(configure_google(vault, credentials_path=args.credentials, token_path=args.token, calendar_id=args.calendar_id), args.as_json)
        elif args.action == "auth":
            if args.credentials or args.token:
                gateway = GoogleCalendarGateway(vault, credentials_path=args.credentials, token_path=args.token, calendar_id=args.calendar_id)
            if not isinstance(gateway, GoogleCalendarGateway):
                raise SystemExit("Run calendar configure-google first, or pass --credentials")
            gateway.authorize()
            output({"authorized": True, "token_path": str(gateway.token_path)}, args.as_json)
        elif args.action == "list":
            output(gateway.read(), args.as_json)
        elif args.action == "add":
            if not args.title or not args.start:
                raise SystemExit("calendar add requires --title and --start")
            output(gateway.write_event(title=args.title, start=args.start, end=args.end, duration_minutes=args.duration, description=args.description, location=args.location, attendees=args.attendee, send_updates=args.send_updates, approved=args.approved), args.as_json)
        elif args.action == "update":
            if not args.value:
                raise SystemExit("calendar update requires EVENT_ID")
            output(gateway.update_event(args.value, title=args.title, start=args.start, end=args.end, description=args.description or None, location=args.location or None, approved=args.approved), args.as_json)
        else:
            if not args.value or not args.title:
                raise SystemExit("calendar link requires Ticket ID and --title EVENT_ID")
            output(serialize_entity(gateway.link_ticket(args.value, args.title)), args.as_json)
        return 0
    if args.command == "search":
        index = Index(vault)
        if args.mode == "fts":
            rows = index.fts(args.query, args.limit)
        elif args.mode == "semantic":
            rows = index.semantic(args.query, args.limit)
        else:
            rows = hybrid(index, args.query, args.limit)
        if args.neighbors:
            neighbor_ids = {row["id"] for row in rows}
            rows = rows + [neighbor for entity_id in neighbor_ids for neighbor in index.neighbors(entity_id)]
        output(rows[: args.limit], args.as_json)
        return 0
    if args.command == "context":
        output(ContextBuilder(vault, args.role).build(args.ticket_id, args.query), args.as_json)
        return 0
    if args.command == "delegate":
        result = Executor(vault, args.role).record_result(args.ticket_id, result_status=args.result_status, summary=args.summary, artifacts=args.artifact, proposed_next_action=args.next_action, recommended_ticket_status=args.recommended_status, waiting_for=args.waiting_for)
        output(result, args.as_json)
        return 0
    return 1


def hybrid(index: Index, query: str, limit: int) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for rank, row in enumerate(index.fts(query, limit), start=1):
        merged.setdefault(row["id"], {**row, "retrieval_sources": []})["retrieval_sources"].append("fts")
        merged[row["id"]]["hybrid_score"] = merged[row["id"]].get("hybrid_score", 0) + 1 / rank
    for rank, row in enumerate(index.semantic(query, limit), start=1):
        merged.setdefault(row["id"], {**row, "retrieval_sources": []})["retrieval_sources"].append("semantic")
        merged[row["id"]]["hybrid_score"] = merged[row["id"]].get("hybrid_score", 0) + row.get("semantic_score", 0) + 1 / rank
    return sorted(merged.values(), key=lambda row: row.get("hybrid_score", 0), reverse=True)[:limit]


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
