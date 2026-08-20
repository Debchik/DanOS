"""Repository-only, privacy-safe Developer Mode sessions.

This module deliberately has no dependency on the Personal OS Vault, Planner,
Calendar, or agent context. Its sole responsibility is a scoped coding loop in
an isolated Git worktree.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable


SESSION_PATTERN = re.compile(r"^DEV-(\d{4,})$")
SAFE_BRANCH_PREFIX = "dev/DEV-"
SYSTEM_INSTRUCTION = """You are Codex Developer modifying the existing Personal Agent OS application.
Inspect the real selected source files before editing. Prefer the smallest compatible UI change.
Do not modify Personal OS business logic, schemas, Vault data, GTD semantics, Planner, Calendar,
agent contracts, secrets, or files outside this Git worktree. Do not read PersonalOS/.
Do not commit, reset, force-push, or create branches. Run relevant checks and report changed files."""


@dataclass
class DeveloperSession:
    path: Path
    data: dict[str, Any]

    @property
    def id(self) -> str:
        return str(self.data["id"])


class DeveloperSessionManager:
    def __init__(self, repo_root: str | Path, *, runner: Callable[..., subprocess.CompletedProcess[str]] | None = None):
        self.repo_root = Path(repo_root).resolve()
        self.state_root = self.repo_root / ".danos-dev"
        self.sessions_root = self.state_root / "sessions"
        self.worktrees_root = self.repo_root.parent / ".danos-worktrees"
        self.runner = runner or subprocess.run

    def create(self, request: dict[str, Any]) -> DeveloperSession:
        self._assert_repository()
        instruction = str(request.get("instruction") or "").strip()
        if not instruction:
            raise ValueError("Developer instruction is required")
        if len(instruction) > 20_000:
            raise ValueError("Developer instruction is too long")
        session_id = self._next_id()
        now = self._now()
        data = {
            "id": session_id,
            "status": "request_ready",
            "created_at": now,
            "updated_at": now,
            "route": self._sanitize_ui_context(request.get("ui_context") or {}).get("route", "#today"),
            "selected_component": self._sanitize_ui_context(request.get("ui_context") or {}).get("component_name"),
            "ui_context": self._sanitize_ui_context(request.get("ui_context") or {}),
            "messages": [{"role": "user", "instruction": instruction, "created_at": now}],
            "repository_context": self._repository_context(),
            "branch": None,
            "base_commit": self._git("rev-parse", "HEAD").strip(),
            "worktree": None,
            "changed_files": [],
            "checks": [],
            "result": {},
            "system_instruction": SYSTEM_INSTRUCTION,
        }
        return self._write(data)

    def list(self) -> list[DeveloperSession]:
        if not self.sessions_root.exists():
            return []
        return sorted((self._read(path) for path in self.sessions_root.glob("DEV-*.json")), key=lambda session: session.id, reverse=True)

    def get(self, session_id: str) -> DeveloperSession:
        self._validate_session_id(session_id)
        path = self.sessions_root / f"{session_id}.json"
        if not path.exists():
            raise KeyError(f"Developer session not found: {session_id}")
        return self._read(path)

    def append_message(self, session_id: str, instruction: str) -> DeveloperSession:
        session = self.get(session_id)
        if session.data["status"] in {"accepted", "rolled_back"}:
            raise ValueError("Cannot update a closed Developer session")
        instruction = instruction.strip()
        if not instruction:
            raise ValueError("Developer instruction is required")
        session.data["messages"].append({"role": "user", "instruction": instruction[:20_000], "created_at": self._now()})
        session.data["status"] = "request_ready"
        return self._write(session.data)

    def prepare_worktree(self, session_id: str) -> DeveloperSession:
        session = self.get(session_id)
        self._assert_safe_development_branch()
        if session.data.get("worktree"):
            path = Path(session.data["worktree"])
            if path.exists():
                return session
        worktree = (self.worktrees_root / session.id).resolve()
        self._assert_worktree_path(worktree, session.id)
        self.worktrees_root.mkdir(parents=True, exist_ok=True)
        branch = f"{SAFE_BRANCH_PREFIX}{session.id[4:]}"
        self._git("worktree", "add", "-b", branch, str(worktree), session.data["base_commit"])
        session.data.update(branch=branch, worktree=str(worktree), status="worktree_ready")
        return self._write(session.data)

    def run(self, session_id: str) -> DeveloperSession:
        session = self.prepare_worktree(session_id)
        worktree = Path(session.data["worktree"])
        session.data["status"] = "codex_working"
        self._write(session.data)
        command = ["codex", "exec", "--sandbox", "workspace-write", "--cd", str(worktree), self._prompt(session.data)]
        try:
            completed = self.runner(command, cwd=worktree, capture_output=True, text=True, timeout=900, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            session.data.update(status="failed", result={"summary": f"Codex could not run: {exc}"})
            return self._write(session.data)
        checks = self._run_checks(worktree)
        changed_files = self._changed_files(session.data)
        self._assert_safe_changed_files(changed_files)
        session.data.update(
            changed_files=changed_files,
            checks=checks,
            result={"summary": (completed.stdout or completed.stderr or "Codex finished.")[-8_000:], "returncode": completed.returncode},
            status="changes_ready" if completed.returncode == 0 and all(check["passed"] for check in checks) else "checks_failed",
        )
        if session.data["status"] == "changes_ready":
            session.data["preview"] = self._start_preview(worktree)
        return self._write(session.data)

    def diff(self, session_id: str) -> dict[str, Any]:
        session = self.get(session_id)
        if not session.data.get("worktree"):
            return {"files": [], "stat": "", "diff": ""}
        worktree = Path(session.data["worktree"])
        self._assert_worktree_path(worktree, session.id)
        base = str(session.data["base_commit"])
        return {
            "files": self._changed_files(session.data),
            "stat": self._git_at(worktree, "diff", "--numstat", base),
            "diff": self._git_at(worktree, "diff", "--no-ext-diff", base),
        }

    def accept(self, session_id: str) -> DeveloperSession:
        session = self.get(session_id)
        if session.data["status"] != "changes_ready":
            raise ValueError("Only a successfully checked preview can be accepted")
        worktree = Path(session.data["worktree"])
        changed = self._changed_files(session.data)
        if not changed:
            raise ValueError("There are no changes to accept")
        self._assert_safe_changed_files(changed)
        self._git_at(worktree, "add", "--", *changed)
        summary = self._instruction_summary(session.data["messages"][-1]["instruction"])
        self._git_at(worktree, "commit", "-m", f"dev-ui: {session.id} {summary}")
        session.data.update(status="accepted", accepted_commit=self._git_at(worktree, "rev-parse", "HEAD").strip())
        return self._write(session.data)

    def rollback(self, session_id: str) -> DeveloperSession:
        session = self.get(session_id)
        if session.data["status"] == "accepted":
            raise ValueError("Accepted changes require an explicit future revert workflow")
        if session.data["status"] == "rolled_back":
            return session
        worktree_value = session.data.get("worktree")
        branch = session.data.get("branch")
        if worktree_value:
            worktree = Path(worktree_value)
            self._assert_worktree_path(worktree, session.id)
            if worktree.exists():
                self._stop_preview(session.data.get("preview"))
                self._git("worktree", "remove", "--force", str(worktree))
        if branch:
            if not str(branch).startswith(SAFE_BRANCH_PREFIX):
                raise PermissionError("Refusing to delete a non-session branch")
            self._git("branch", "-D", str(branch))
        session.data["status"] = "rolled_back"
        return self._write(session.data)

    def _prompt(self, data: dict[str, Any]) -> str:
        user_instruction = data["messages"][-1]["instruction"]
        context = json.dumps(data["ui_context"], ensure_ascii=False, indent=2)
        return f"{SYSTEM_INSTRUCTION}\n\nSelected UI context (sanitized):\n{context}\n\nUser request in Russian:\n{user_instruction}\n"

    def _run_checks(self, worktree: Path) -> list[dict[str, Any]]:
        commands = [
            ["python3", "-m", "unittest", "discover", "-s", "tests", "-v"],
            ["node", "--check", "danos/static/app.js"],
            ["node", "--check", "danos/static/developer.js"],
        ]
        checks = []
        for command in commands:
            completed = subprocess.run(command, cwd=worktree, capture_output=True, text=True, timeout=300, check=False)
            checks.append({"command": " ".join(command), "passed": completed.returncode == 0, "output": (completed.stdout + completed.stderr)[-4_000:]})
        return checks

    def _start_preview(self, worktree: Path) -> dict[str, Any]:
        """Start a preview against an empty disposable Vault, never user data."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = int(probe.getsockname()[1])
        vault = worktree / ".danos-preview-vault"
        process = subprocess.Popen(
            ["python3", "-m", "danos.web", "--vault", str(vault), "--port", str(port)],
            cwd=worktree,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return {"url": f"http://127.0.0.1:{port}", "pid": process.pid, "vault": str(vault)}

    @staticmethod
    def _stop_preview(preview: Any) -> None:
        if not isinstance(preview, dict) or not isinstance(preview.get("pid"), int):
            return
        try:
            os.kill(preview["pid"], 15)
        except ProcessLookupError:
            return

    def _changed_files(self, data: dict[str, Any]) -> list[str]:
        if not data.get("worktree"):
            return []
        worktree = Path(data["worktree"])
        names = self._git_at(worktree, "diff", "--name-only", str(data["base_commit"])).splitlines()
        return [name for name in names if name]

    def _assert_safe_changed_files(self, files: list[str]) -> None:
        prohibited = ("PersonalOS/", ".danos-dev/", ".git", ".env", "credentials", "token")
        for file in files:
            normalized = file.replace("\\", "/")
            if normalized.startswith("/") or ".." in Path(normalized).parts or any(value in normalized for value in prohibited):
                raise PermissionError(f"Developer session changed protected file: {file}")

    def _sanitize_ui_context(self, raw: dict[str, Any]) -> dict[str, Any]:
        allowed = {"route", "component_name", "component_path", "source_file", "source_line", "parent_components", "props_summary", "dom_summary", "css_classes", "data_attributes"}
        result: dict[str, Any] = {}
        for key in allowed:
            value = raw.get(key)
            if key == "dom_summary" and value is not None:
                result[key] = self._sanitize_dom(str(value))
            elif key == "parent_components" and isinstance(value, list):
                result[key] = [str(item)[:160] for item in value[:20]]
            elif key == "css_classes" and isinstance(value, list):
                result[key] = [str(item)[:120] for item in value[:30]]
            elif key == "data_attributes" and isinstance(value, dict):
                result[key] = {str(name): str(item)[:160] for name, item in value.items() if str(name).startswith("dev")}
            elif value is not None:
                result[key] = str(value)[:2_000]
        entity_context = raw.get("entity_context") or {}
        if isinstance(entity_context, dict):
            result["entity_context"] = {str(key): f"[{str(key).upper()}]" for key in entity_context}
        return result

    @staticmethod
    def _sanitize_dom(value: str) -> str:
        value = re.sub(r">[^<]+<", ">[TEXT]<", value)
        value = re.sub(r"\s(?:value|href|src|title)=['\"][^'\"]*['\"]", "", value)
        return value[:8_000]

    def _repository_context(self) -> dict[str, Any]:
        return {"repo_root": str(self.repo_root), "current_branch": self._git("branch", "--show-current").strip(), "current_commit": self._git("rev-parse", "HEAD").strip(), "dirty_files": self._git("status", "--porcelain").splitlines()}

    def _assert_repository(self) -> None:
        try:
            root = Path(self._git("rev-parse", "--show-toplevel").strip()).resolve()
        except RuntimeError as exc:
            raise PermissionError("Developer Mode requires a Git repository") from exc
        if root != self.repo_root:
            raise PermissionError("Developer repository root does not match the application workspace")

    def _assert_safe_development_branch(self) -> None:
        self._assert_repository()
        branch = self._git("branch", "--show-current").strip()
        if branch in {"", "main", "master"} or not branch.startswith("dev/"):
            raise PermissionError("Developer Mode may run only from a non-default dev/* branch")
        if self._git("status", "--porcelain").strip():
            raise PermissionError("Commit or stash application changes before starting an isolated Codex session")

    def _assert_worktree_path(self, path: Path, session_id: str) -> None:
        expected = (self.worktrees_root / session_id).resolve()
        if path != expected or not path.is_relative_to(self.worktrees_root.resolve()):
            raise PermissionError("Unsafe Developer worktree path")

    def _git(self, *args: str) -> str:
        completed = subprocess.run(["git", *args], cwd=self.repo_root, capture_output=True, text=True, check=False)
        if completed.returncode:
            raise RuntimeError((completed.stderr or completed.stdout).strip())
        return completed.stdout

    def _git_at(self, worktree: Path, *args: str) -> str:
        self._assert_worktree_path(worktree, worktree.name)
        completed = subprocess.run(["git", *args], cwd=worktree, capture_output=True, text=True, check=False)
        if completed.returncode:
            raise RuntimeError((completed.stderr or completed.stdout).strip())
        return completed.stdout

    def _next_id(self) -> str:
        values = [int(match.group(1)) for session in self.list() if (match := SESSION_PATTERN.match(session.id))]
        return f"DEV-{max(values, default=0) + 1:04d}"

    def _write(self, data: dict[str, Any]) -> DeveloperSession:
        self.sessions_root.mkdir(parents=True, exist_ok=True)
        data = dict(data)
        data["updated_at"] = self._now()
        path = self.sessions_root / f"{data['id']}.json"
        fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return DeveloperSession(path, data)

    @staticmethod
    def _read(path: Path) -> DeveloperSession:
        return DeveloperSession(path, json.loads(path.read_text(encoding="utf-8")))

    @staticmethod
    def _validate_session_id(session_id: str) -> None:
        if not SESSION_PATTERN.match(session_id):
            raise ValueError("Invalid Developer session ID")

    @staticmethod
    def _instruction_summary(value: str) -> str:
        return " ".join(value.split())[:72] or "update"

    @staticmethod
    def _now() -> str:
        return datetime.now().astimezone().isoformat(timespec="seconds")
