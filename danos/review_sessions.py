"""Canonical resumable Inbox Review sessions stored in the Vault."""

from __future__ import annotations

from .entities import inbox_review_session
from .markdown import MarkdownEntity
from .storage import Vault, now_local


def _unprocessed_inbox(vault: Vault) -> list[MarkdownEntity]:
    return sorted(
        (entity for entity in vault.entities() if entity.type == "inbox" and not entity.metadata.get("processed_at")),
        key=lambda entity: (str(entity.metadata.get("captured_at") or entity.metadata.get("created") or ""), entity.id),
    )


def create_or_resume_session(vault: Vault) -> MarkdownEntity:
    active = sorted(
        (entity for entity in vault.entities() if entity.type == "inbox-review" and entity.metadata.get("status") == "active"),
        key=lambda entity: str(entity.metadata.get("started_at", "")),
    )
    if active:
        return refresh_session(vault, active[-1].id)
    items = _unprocessed_inbox(vault)
    if not items:
        completed = sorted(
            (entity for entity in vault.entities() if entity.type == "inbox-review" and entity.metadata.get("status") == "completed"),
            key=lambda entity: str(entity.metadata.get("completed_at") or entity.metadata.get("started_at", "")),
        )
        if completed:
            return completed[-1]
    metadata, body = inbox_review_session(vault, current_item_id=items[0].id if items else None, item_ids=[item.id for item in items])
    if not items:
        metadata.update(status="completed", completed_at=now_local())
    return vault.write(metadata, body, action="start_inbox_review", reason="Start Inbox Review").entity


def refresh_session(vault: Vault, session_id: str) -> MarkdownEntity:
    session = vault.by_id(session_id)
    if session.type != "inbox-review":
        raise ValueError(f"Not an Inbox Review session: {session_id}")
    item_ids = list(session.metadata.get("item_ids") or [])
    pending = [item_id for item_id in item_ids if not vault.by_id(item_id).metadata.get("processed_at")]
    processed = len(item_ids) - len(pending)
    patch = {"items_total": len(item_ids), "items_processed": processed, "current_item_id": pending[0] if pending else None}
    if not pending:
        patch.update(status="completed", completed_at=session.metadata.get("completed_at") or now_local())
    return vault.update(session_id, patch, action="refresh_inbox_review", reason="Refresh Inbox Review progress").entity


def advance_session(vault: Vault, session_id: str, inbox_id: str) -> MarkdownEntity:
    session = vault.by_id(session_id)
    if session.type != "inbox-review":
        raise ValueError(f"Not an Inbox Review session: {session_id}")
    if inbox_id not in (session.metadata.get("item_ids") or []):
        raise ValueError(f"Inbox Item is not in session: {inbox_id}")
    return refresh_session(vault, session_id)


def complete_session(vault: Vault, session_id: str) -> MarkdownEntity:
    session = vault.by_id(session_id)
    if session.type != "inbox-review":
        raise ValueError(f"Not an Inbox Review session: {session_id}")
    return vault.update(session_id, {"status": "completed", "completed_at": now_local(), "current_item_id": None}, action="complete_inbox_review", reason="Complete Inbox Review").entity
