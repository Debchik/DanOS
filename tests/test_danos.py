import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from danos.agents import Executor
from danos.calendar import CalendarGateway
from danos.indexes import Index
from danos.planner import Planner
from danos.storage import Vault
from danos.validator import validate_vault
from danos.views import ViewBuilder
from danos.yaml_codec import dumps, loads


class VaultTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.vault = Vault(self.temp.name)
        self.vault.initialize()
        self.planner = Planner(self.vault)

    def tearDown(self):
        self.temp.cleanup()

    def test_yaml_nested_values_round_trip(self):
        value = loads("""priority:\n  urgent: false\n  important: true\ntags:\n  - ticket\ncalendar:\n  provider:\n""")
        self.assertEqual(value["priority"]["important"], True)
        self.assertEqual(value["tags"], ["ticket"])
        self.assertEqual(loads(dumps(value)), value)

    def test_create_transition_and_validate(self):
        ticket = self.planner.create_ticket("Подать документы", "university")
        self.assertEqual(ticket.id, "T-0001")
        with self.assertRaises(ValueError):
            self.planner.transition(ticket.id, "waiting")
        self.planner.transition(ticket.id, "waiting", waiting_type="person", waiting_for="Секретарь")
        report = validate_vault(self.vault)
        self.assertTrue(report.valid, report.errors)
        self.planner.transition(ticket.id, "queued")
        self.planner.transition(ticket.id, "deferred", resume_after=(date.today() + timedelta(days=1)).isoformat())
        self.assertEqual(self.vault.by_id(ticket.id).metadata["status"], "deferred")

    def test_duplicate_id_is_rejected(self):
        first = self.planner.create_ticket("Первый", "work")
        with self.assertRaises(ValueError):
            self.vault.write(dict(first.metadata), first.body, path=Path(self.temp.name) / "02_Areas" / "work" / "Tickets" / "duplicate.md")

    def test_update_preserves_unknown_metadata_and_audits(self):
        ticket = self.planner.create_ticket("Сохранить поле", "work")
        self.vault.update(ticket.id, {"future_field": {"keep": True}, "deadline": "2026-08-30"})
        current = self.vault.by_id(ticket.id)
        self.assertEqual(current.metadata["future_field"], {"keep": True})
        audit_lines = (Path(self.temp.name) / "00_System" / "audit" / "events.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertTrue(any('"entity_id": "T-0001"' in line and '"action": "update"' in line for line in audit_lines))

    def test_views_do_not_duplicate_ticket_body(self):
        ticket = self.planner.create_ticket("Подготовить отчёт", "work")
        ViewBuilder(self.vault).rebuild()
        view = Path(self.temp.name) / "05_Dashboards" / "backlog.md"
        self.assertIn(f"[[{ticket.id}]]", view.read_text(encoding="utf-8"))
        self.assertNotIn("## Контекст", view.read_text(encoding="utf-8"))
        self.assertEqual(len([entity for entity in self.vault.entities() if entity.id == ticket.id]), 1)

    def test_retrieval_and_graph(self):
        project = self.planner.create_project("Сдать проект", "side-hustle", "Отправить результат")
        ticket = self.planner.create_ticket("Отправить результат", "side-hustle", project.id)
        count = Index(self.vault).rebuild()
        self.assertGreaterEqual(count, 7)
        self.assertEqual(Index(self.vault).exact(ticket.id)["project"], project.id)
        self.assertTrue(Index(self.vault).fts("результат"))
        self.assertTrue(any(row["id"] == project.id for row in Index(self.vault).neighbors(ticket.id)))

    def test_calendar_requires_approval_and_can_link(self):
        gateway = CalendarGateway(self.vault)
        with self.assertRaises(PermissionError):
            gateway.write_event(title="Встреча", start="2026-08-21T10:00:00+03:00")
        event = gateway.write_event(title="Встреча", start="2026-08-21T10:00:00+03:00", approved=True)
        ticket = self.planner.create_ticket("Подготовиться к встрече", "events")
        gateway.link_ticket(ticket.id, event["event_id"])
        self.assertEqual(self.vault.by_id(ticket.id).metadata["calendar"]["event_id"], event["event_id"])
        self.assertTrue(self.vault.by_id(ticket.id).metadata["calendar"]["duration_is_estimate"])

    def test_executor_context_and_result_contract(self):
        ticket = self.planner.create_ticket("Исследовать задачу", "side-hustle")
        self.planner.update_ticket(ticket.id, allowed_agent_roles=["planner", "research"])
        result = Executor(self.vault, "research").record_result(ticket.id, result_status="success", summary="Готово", recommended_ticket_status="done")
        self.assertEqual(result["ticket_id"], ticket.id)
        self.assertEqual(result["recommended_ticket_status"], "done")
        self.assertEqual(self.vault.by_id(ticket.id).metadata["status"], "done")
        self.assertTrue(list((Path(self.temp.name) / "00_System" / "worklogs").glob("WORKLOG-*.md")))


if __name__ == "__main__":
    unittest.main()
