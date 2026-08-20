"""Contract validator for the canonical Vault."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from .markdown import MarkdownEntity
from .storage import Vault, link_id


STATUS_VALUES = {"inbox", "queued", "in_progress", "waiting", "deferred", "done", "cancelled"}
WAITING_TYPES = {"person", "event", "time", "agent", "external"}
PROJECT_STATUSES = {"planned", "active", "waiting", "completed", "cancelled", "archived"}
SENSITIVITY = {"public", "internal", "private", "restricted"}
ID_PATTERNS = {
    "area": re.compile(r"^AREA-[A-Z0-9-]+$"),
    "project": re.compile(r"^PRJ-[A-Z0-9-]+$"),
    "ticket": re.compile(r"^T-[A-Z0-9-]+$"),
    "inbox": re.compile(r"^IN-[A-Z0-9-]+$"),
    "knowledge": re.compile(r"^NOTE-[A-Z0-9-]+$"),
    "daily-review": re.compile(r"^REV-D-\d{4}-\d{2}-\d{2}$"),
    "weekly-review": re.compile(r"^REV-W-\d{4}-W\d{2}$"),
    "agent-worklog": re.compile(r"^WORKLOG-[A-Z0-9-]+$"),
    "inbox-review": re.compile(r"^IR-\d+$"),
}


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors


def validate_vault(vault: Vault) -> ValidationReport:
    report = ValidationReport()
    entities = vault.entities()
    seen: dict[str, MarkdownEntity] = {}
    for entity in entities:
        metadata = entity.metadata
        entity_id = entity.id
        entity_type = entity.type
        if entity_id in seen:
            report.errors.append(f"Duplicate ID {entity_id}: {seen[entity_id].path} and {entity.path}")
        seen[entity_id] = entity
        report.errors.extend(f"{entity.path}: {error}" for error in validate_entity_metadata(metadata))
    _validate_links(report, seen)
    return report


def validate_entity_metadata(metadata: dict[str, object]) -> list[str]:
    """Validate one entity before an atomic Vault write.

    This intentionally checks only intrinsic fields. Referential checks need the
    full Vault and remain in ``validate_vault``.
    """
    errors: list[str] = []
    entity_id = str(metadata.get("id", ""))
    entity_type = str(metadata.get("type", ""))
    if entity_type not in ID_PATTERNS:
        return [f"unsupported type {entity_type!r}"]
    if not ID_PATTERNS[entity_type].match(entity_id):
        errors.append(f"invalid ID {entity_id!r} for {entity_type}")
    if entity_type not in {"inbox", "daily-review", "weekly-review", "agent-worklog", "inbox-review"} and not metadata.get("title"):
        errors.append("title is required")
    sensitivity = metadata.get("sensitivity", "private")
    if sensitivity not in SENSITIVITY:
        errors.append(f"invalid sensitivity {sensitivity!r}")
    if entity_type == "area" and (not metadata.get("slug") or metadata.get("status") != "active"):
        errors.append("Area requires slug and active status")
    elif entity_type == "project":
        if metadata.get("status") not in PROJECT_STATUSES:
            errors.append("invalid Project status")
        if not metadata.get("area"):
            errors.append("Project requires area")
    elif entity_type == "ticket":
        status = metadata.get("status")
        if status not in STATUS_VALUES:
            errors.append(f"invalid Ticket status {status!r}")
        if not metadata.get("area"):
            errors.append("Ticket requires area")
        if status == "waiting" and (metadata.get("waiting_type") not in WAITING_TYPES or not metadata.get("waiting_for")):
            errors.append("waiting Ticket requires waiting_type and waiting_for")
        if status == "deferred" and not metadata.get("resume_after"):
            errors.append("deferred Ticket requires resume_after")
        priority = metadata.get("priority")
        if priority is not None and (not isinstance(priority, dict) or not isinstance(priority.get("urgent"), bool) or not isinstance(priority.get("important"), bool)):
            errors.append("priority requires boolean urgent and important")
    elif entity_type == "daily-review" and not metadata.get("date"):
        errors.append("daily review requires date")
    elif entity_type == "weekly-review" and not metadata.get("week"):
        errors.append("weekly review requires week")
    elif entity_type == "inbox-review":
        if metadata.get("status") not in {"active", "completed"}:
            errors.append("invalid Inbox Review status")
        for field in ("items_total", "items_processed"):
            if not isinstance(metadata.get(field), int) or metadata[field] < 0:
                errors.append(f"{field} must be a non-negative integer")
        if metadata.get("items_processed", 0) > metadata.get("items_total", 0):
            errors.append("items_processed cannot exceed items_total")
        if metadata.get("status") == "active" and not metadata.get("current_item_id") and metadata.get("items_total", 0) > 0:
            errors.append("active Inbox Review requires current_item_id")
    return errors


def _validate_links(report: ValidationReport, entities: dict[str, MarkdownEntity]) -> None:
    for entity in entities.values():
        for key in ("area", "project"):
            value = entity.metadata.get(key)
            if value:
                target = link_id(value)
                if target and target not in entities:
                    report.errors.append(f"{entity.path}: {key} link points to missing {target}")
        for key in ("blocks", "blocked_by", "related", "areas", "projects"):
            values = entity.metadata.get(key, []) or []
            if not isinstance(values, list):
                report.errors.append(f"{entity.path}: {key} must be a list")
                continue
            for value in values:
                target = link_id(value)
                if target and target not in entities:
                    report.warnings.append(f"{entity.path}: {key} link points to missing {target}")
