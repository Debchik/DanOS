import tempfile
import unittest
from datetime import date
from pathlib import Path

from danos.planner import Planner
from danos.review_sessions import create_or_resume_session
from danos.services import PersonalOSService
from danos.storage import Vault


class InboxReviewServiceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.vault = Vault(self.temp.name)
        self.vault.initialize()
        self.planner = Planner(self.vault)

    def tearDown(self):
        self.temp.cleanup()

    def test_inbox_review_session_persists_and_resumes(self):
        first = self.planner.create_inbox("Написать преподавателю")
        session = create_or_resume_session(self.vault)
        self.assertEqual(session.metadata["current_item_id"], first.id)
        self.assertEqual(create_or_resume_session(self.vault).id, session.id)

    def test_completed_before_review_is_audited_and_not_in_inbox(self):
        item = self.planner.create_inbox("Позвонить")
        ticket = PersonalOSService(self.vault).mark_inbox_done(item.id)
        self.assertTrue(ticket.metadata["completed_before_review"])
        self.assertNotIn(item.id, {entity.id for entity in self.planner.list_inbox()})
        self.assertTrue((Path(self.temp.name) / "00_System" / "audit" / "events.jsonl").exists())

    def test_today_exposes_due_resumed_waiting_and_priority_groups(self):
        payload = PersonalOSService(self.vault).get_today_context(date.today())
        self.assertEqual(set(payload), {"date", "calendar", "current_work", "focus", "inbox_count"})
        self.assertEqual(set(payload["current_work"]), {"in_progress", "urgent_important", "relevant", "overdue", "resumed", "waiting"})

    def test_process_inbox_ticket_keeps_provenance(self):
        item = self.planner.create_inbox("Подать заявку")
        ticket = PersonalOSService(self.vault).process_inbox_item(
            item.id,
            {"outcome": "ticket", "area": "university", "title": "Подать заявку"},
        )
        self.assertEqual(ticket.metadata["provenance"]["inbox_id"], item.id)
        self.assertNotIn(item.id, {entity.id for entity in self.planner.list_inbox()})

    def test_project_state_uses_explicit_ticket_progress_and_audit_timeline(self):
        project = self.planner.create_project("Сдать отчёт", "work", "Отчёт принят")
        first = self.planner.create_ticket("Написать", "work", project.id)
        second = self.planner.create_ticket("Отправить", "work", project.id)
        self.planner.transition(first.id, "done")
        state = PersonalOSService(self.vault).get_project_state(project.id)
        self.assertEqual(state["progress"], {"completed": 1, "total": 2, "kind": "tickets"})
        self.assertTrue(state["recent_activity"])
        self.assertEqual(state["next_action"]["id"], second.id)

    def test_this_week_reasons_are_explainable(self):
        project = self.planner.create_project("Сдать отчёт", "work", "Отчёт принят", deadline=date.today().isoformat())
        projects = PersonalOSService(self.vault).get_this_week_projects(date.today())
        match = next(item for item in projects if item["id"] == project.id)
        self.assertIn("upcoming_deadline", match["reasons"])


if __name__ == "__main__":
    unittest.main()
