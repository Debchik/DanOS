"""Permission-aware path and context filtering."""

from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Any

from .yaml_codec import loads


class PermissionPolicy:
    def __init__(self, vault_root: Path):
        self.vault_root = vault_root
        self.path = vault_root / "00_System" / "policies" / "permissions.yaml"
        self.data: dict[str, Any] = {}
        if self.path.exists():
            self.data = loads(self.path.read_text(encoding="utf-8"))

    def allowed(self, relative_path: str | Path, *, action: str = "read", role: str = "planner", sensitivity: str = "private") -> bool:
        relative = str(relative_path).replace("\\", "/")
        if sensitivity == "restricted" and role not in self.data.get("restricted_roles", []):
            return False
        scopes = self.data.get("read_scopes" if action == "read" else "write_scopes", ["**"])
        if isinstance(scopes, str):
            scopes = [scopes]
        return any(fnmatch.fnmatch(relative, pattern) or fnmatch.fnmatch(relative, pattern.replace("/**", "/*")) for pattern in scopes)

    def can_tool(self, tool: str, *, approval: bool = False) -> bool:
        value = (self.data.get("tools") or {}).get(tool, "deny")
        return value == "allow" or (value == "approval" and approval)
