import subprocess
import tempfile
import unittest
from pathlib import Path

from danos.developer_sessions import DeveloperSessionManager


class DeveloperSessionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()
        self._git("init", "-b", "main")
        self._git("config", "user.name", "Test User")
        self._git("config", "user.email", "test@example.com")
        (self.repo / "danos").mkdir()
        (self.repo / "danos" / "static").mkdir()
        (self.repo / ".gitignore").write_text(".danos-dev/\n", encoding="utf-8")
        (self.repo / "danos" / "static" / "app.js").write_text("console.log('app');\n", encoding="utf-8")
        (self.repo / "danos" / "static" / "developer.js").write_text("console.log('developer');\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-m", "baseline")
        self._git("switch", "-c", "dev/ui-live")
        self.manager = DeveloperSessionManager(self.repo, runner=self._fake_runner)

    def tearDown(self):
        self.temp.cleanup()

    def _git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True, text=True)

    @staticmethod
    def _fake_runner(command, **_kwargs):
        return subprocess.CompletedProcess(command, 0, stdout="Codex complete", stderr="")

    def test_created_session_is_outside_vault_and_sanitizes_dom(self):
        session = self.manager.create({"instruction": "Сделай badge компактнее", "ui_context": {"dom_summary": "<p>Иван</p>", "entity_context": {"ticket_id": "T-1"}}})
        self.assertTrue(session.path.is_relative_to(self.repo / ".danos-dev"))
        self.assertNotIn("Иван", session.data["ui_context"]["dom_summary"])
        self.assertEqual(session.data["ui_context"]["entity_context"], {"ticket_id": "[TICKET_ID]"})

    def test_run_rejects_default_branch_and_never_uses_primary_worktree(self):
        self._git("switch", "main")
        session = self.manager.create({"instruction": "Измени CSS", "ui_context": {}})
        with self.assertRaises(PermissionError):
            self.manager.run(session.id)

    def test_rollback_only_removes_its_own_unaccepted_worktree(self):
        session = self.manager.create({"instruction": "CSS", "ui_context": {}})
        self.manager.prepare_worktree(session.id)
        self.manager.rollback(session.id)
        self.assertEqual(self.manager.get(session.id).data["status"], "rolled_back")
        self.assertTrue((self.repo / "danos" / "static" / "app.js").exists())


if __name__ == "__main__":
    unittest.main()
