"""Append-only audit records for every runtime write."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def append_event(vault_root: Path, *, agent: str, action: str, entity_id: str, file: Path, before: str, after: str, approval: str = "not_required", reason: str = "") -> None:
    audit_dir = vault_root / "00_System" / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    event: dict[str, Any] = {
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "agent": agent,
        "action": action,
        "entity_id": entity_id,
        "file": str(file.relative_to(vault_root)),
        "before_hash": content_hash(before),
        "after_hash": content_hash(after),
        "approval": approval,
        "reason": reason,
    }
    with (audit_dir / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
