"""Canonical Markdown vault storage.

All mutations go through this module so IDs, atomic writes, audit events and
index invalidation stay consistent.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

from .audit import append_event
from .ids import PREFIXES, next_numeric_id
from .markdown import MarkdownEntity, parse_markdown, render_markdown


AREA_TITLES = {
    "university": "Университет",
    "work": "Работа",
    "events": "Встречи и события",
    "hobbies": "Хобби",
    "side-hustle": "Side Hustle",
}


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def today() -> str:
    return date.today().isoformat()


@dataclass
class WriteResult:
    entity: MarkdownEntity
    created: bool


class Vault:
    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()

    def ensure_layout(self) -> None:
        for relative in (
            "00_System/config",
            "00_System/schemas",
            "00_System/prompts",
            "00_System/policies",
            "00_System/indexes",
            "00_System/audit",
            "01_Inbox",
            "02_Areas",
            "03_Knowledge/Notes",
            "03_Knowledge/People",
            "03_Knowledge/Organizations",
            "03_Knowledge/Sources",
            "04_Reviews/Daily",
            "04_Reviews/Weekly",
            "04_Reviews/Inbox",
            "05_Dashboards",
            "06_Attachments",
            "99_Archive",
        ):
            (self.root / relative).mkdir(parents=True, exist_ok=True)

    def files(self) -> Iterable[Path]:
        if not self.root.exists():
            return []
        return (path for path in self.root.rglob("*.md") if ".git" not in path.parts and "templates" not in path.parts)

    def entities(self) -> list[MarkdownEntity]:
        result: list[MarkdownEntity] = []
        for path in self.files():
            try:
                entity = parse_markdown(path)
            except ValueError:
                raise
            if entity.metadata.get("id") and entity.metadata.get("type"):
                result.append(entity)
        return result

    def by_id(self, entity_id: str) -> MarkdownEntity:
        matches = [entity for entity in self.entities() if entity.id == entity_id]
        if not matches:
            raise KeyError(f"Entity not found: {entity_id}")
        if len(matches) > 1:
            raise ValueError(f"Duplicate entity ID: {entity_id}")
        return matches[0]

    def existing_ids(self) -> set[str]:
        return {entity.id for entity in self.entities()}

    def next_id(self, entity_type: str) -> str:
        if entity_type not in PREFIXES:
            raise ValueError(f"No ID prefix configured for type: {entity_type}")
        return next_numeric_id(self.existing_ids(), PREFIXES[entity_type])

    def _path_for(self, metadata: dict[str, Any], *, slug: str | None = None) -> Path:
        entity_type = metadata.get("type")
        if entity_type == "area":
            return self.root / "02_Areas" / str(metadata["slug"]) / "AREA.md"
        if entity_type == "project":
            area_slug = self.area_slug(metadata.get("area"))
            project_slug = slug or slugify(str(metadata.get("title", metadata["id"])))
            return self.root / "02_Areas" / area_slug / "Projects" / project_slug / "PROJECT.md"
        if entity_type == "ticket":
            area_slug = self.area_slug(metadata.get("area"))
            if metadata.get("project"):
                project = self.by_id(link_id(metadata["project"]))
                project_slug = slugify(project.title or project.id)
                return self.root / "02_Areas" / area_slug / "Projects" / project_slug / "Tickets" / f"{metadata['id']}.md"
            return self.root / "02_Areas" / area_slug / "Tickets" / f"{metadata['id']}.md"
        if entity_type == "inbox":
            return self.root / "01_Inbox" / f"{metadata['id']}.md"
        if entity_type == "knowledge":
            return self.root / "03_Knowledge" / "Notes" / f"{metadata['id']}.md"
        if entity_type == "daily-review":
            return self.root / "04_Reviews" / "Daily" / f"{metadata['id']}.md"
        if entity_type == "weekly-review":
            return self.root / "04_Reviews" / "Weekly" / f"{metadata['id']}.md"
        if entity_type == "inbox-review":
            return self.root / "04_Reviews" / "Inbox" / f"{metadata['id']}.md"
        if entity_type == "agent-worklog":
            return self.root / "00_System" / "worklogs" / f"{metadata['id']}.md"
        raise ValueError(f"Unsupported entity type: {entity_type}")

    def write(self, metadata: dict[str, Any], body: str, *, path: Path | None = None, agent: str = "user", action: str = "write", reason: str = "", approval: str = "not_required", allow_create: bool = True, refresh_index: bool = True) -> WriteResult:
        self.ensure_layout()
        entity_id = str(metadata.get("id", ""))
        if not entity_id:
            raise ValueError("Entity ID is required")
        # Validate the entity being written before touching the canonical file.
        # Cross-entity links are validated by the subsequent Vault-wide check.
        from .validator import validate_entity_metadata
        errors = validate_entity_metadata(metadata)
        if errors:
            raise ValueError("; ".join(errors))
        current: MarkdownEntity | None = None
        if path is None:
            try:
                current = self.by_id(entity_id)
                path = current.path
            except KeyError:
                path = self._path_for(metadata)
        path = Path(path)
        duplicate_paths = [entity.path for entity in self.entities() if entity.id == entity_id and entity.path != path]
        if duplicate_paths:
            raise ValueError(f"Duplicate entity ID {entity_id}: {duplicate_paths[0]}")
        if path.exists():
            current = parse_markdown(path)
            if current.id and current.id != entity_id:
                raise ValueError(f"Refusing to overwrite {current.id} with {entity_id}")
            if not allow_create and current is None:
                raise FileNotFoundError(path)
        elif not allow_create:
            raise FileNotFoundError(path)
        if current is None:
            for entity in self.entities():
                if entity.id == entity_id:
                    raise ValueError(f"Duplicate entity ID: {entity_id}")
        rendered = render_markdown(metadata, body)
        before = path.read_text(encoding="utf-8") if path.exists() else ""
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(rendered)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        append_event(self.root, agent=agent, action=action, entity_id=entity_id, file=path, before=before, after=rendered, approval=approval, reason=reason)
        if refresh_index:
            # Import lazily to avoid a storage/index module cycle.
            from .indexes import Index
            Index(self).rebuild()
        return WriteResult(parse_markdown(path), created=not bool(before))

    def update(self, entity_id: str, patch: dict[str, Any], *, body: str | None = None, agent: str = "user", action: str = "update", reason: str = "", approval: str = "not_required") -> WriteResult:
        current = self.by_id(entity_id)
        metadata = dict(current.metadata)
        metadata.update(patch)
        if metadata.get("id") != entity_id:
            raise ValueError("Entity ID cannot be changed")
        if body is None:
            body = current.body
        return self.write(metadata, body, path=current.path, agent=agent, action=action, reason=reason, approval=approval, allow_create=False)

    def area_slug(self, area_link: Any) -> str:
        value = link_id(area_link)
        try:
            area = self.by_id(value)
            return str(area.metadata["slug"])
        except KeyError:
            if value.startswith("AREA-"):
                return value[5:].lower()
            if value in AREA_TITLES:
                return value
            raise ValueError(f"Unknown Area link: {area_link}")

    def area_id(self, area_link: Any) -> str:
        value = link_id(area_link)
        if value.startswith("AREA-"):
            self.by_id(value)
            return value
        if value in AREA_TITLES:
            candidate = f"AREA-{value.upper()}"
            self.by_id(candidate)
            return candidate
        raise ValueError(f"Unknown Area link: {area_link}")

    def initialize(self) -> None:
        self.ensure_layout()
        copy_template(Path(__file__).resolve().parents[1], self.root)
        config = self.root / "00_System" / "config" / "config.yaml"
        if not config.exists():
            config.write_text(
                """version: 1\nautonomy_level: L1\ndefault_sensitivity: private\ncalendar_provider: local\nindex_version: 1\n""",
                encoding="utf-8",
            )
        policy = self.root / "00_System" / "policies" / "permissions.yaml"
        if not policy.exists():
            policy.write_text(
                """default_role: planner\nread_scopes:\n  - '**'\nwrite_scopes:\n  - '01_Inbox/**'\n  - '02_Areas/**'\n  - '03_Knowledge/**'\n  - '04_Reviews/**'\n  - '05_Dashboards/**'\ntools:\n  calendar_read: allow\n  calendar_write: approval\n  external_write: approval\n""",
                encoding="utf-8",
            )
        for slug, title in AREA_TITLES.items():
            path = self.root / "02_Areas" / slug / "AREA.md"
            if not path.exists():
                metadata = {"id": f"AREA-{slug.upper().replace('-', '-')}", "type": "area", "title": title, "slug": slug, "status": "active", "created": today(), "updated": today(), "sensitivity": "private", "tags": ["area"]}
                body = f"# {title}\n\n## Назначение\n\n## Стандарты\n\n## Активные проекты\n\n## Отдельные тикеты\n\n## Ожидание\n\n## Заметки\n"
                self.write(metadata, body, path=path, agent="system", action="initialize", reason="Create canonical Area", refresh_index=False)


def link_id(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.startswith("[[") and text.endswith("]]" ):
        text = text[2:-2]
    return text.split("|")[-1].split("#")[0]


def wikilink(entity_id: str) -> str:
    return f"[[{entity_id}]]"


def slugify(value: str) -> str:
    lowered = value.lower().strip()
    result = []
    for char in lowered:
        if char.isalnum() or char in "-_":
            result.append(char)
        elif result and result[-1] != "-":
            result.append("-")
    return "".join(result).strip("-") or "entity"


def copy_template(source_root: Path, target_root: Path) -> None:
    """Copy user-editable templates if the caller initialized from a repo."""
    source = source_root / "templates"
    target = target_root / "00_System" / "templates"
    if source.exists() and not target.exists():
        shutil.copytree(source, target)
    schemas = source_root / "schemas"
    schema_target = target_root / "00_System" / "schemas"
    if schemas.exists():
        schema_target.mkdir(parents=True, exist_ok=True)
        for schema in schemas.glob("*.json"):
            destination = schema_target / schema.name
            if not destination.exists():
                shutil.copy2(schema, destination)
