import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from danos.web import create_app


class WebApiTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_capture_and_today_share_canonical_vault(self):
        response = self.client.post("/api/inbox", json={"text": "Мысль"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.get("/api/today").json()["inbox_count"], 1)

    def test_process_requires_user_final_decision(self):
        inbox_id = self.client.post("/api/inbox", json={"text": "Мысль"}).json()["id"]
        response = self.client.post(f"/api/inbox/{inbox_id}/process", json={"outcome": "ticket"})
        self.assertEqual(response.status_code, 422)

    def test_web_shell_is_served_in_russian(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Что у тебя появилось?", page.text)
        self.assertIn("Сегодня", page.text)

    def test_review_session_advances_after_confirmed_project_choice(self):
        inbox_id = self.client.post("/api/inbox", json={"text": "Запустить отчёт"}).json()["id"]
        session = self.client.post("/api/inbox-review").json()
        self.assertEqual(session["metadata"]["current_item_id"], inbox_id)
        result = self.client.post(f"/api/inbox/{inbox_id}/process", json={
            "outcome": "project", "area": "work", "title": "Запустить отчёт", "project_outcome": "Отчёт отправлен"
        })
        self.assertEqual(result.status_code, 200)
        current = self.client.get("/api/inbox-review").json()
        self.assertEqual(current["metadata"]["items_processed"], 1)
        self.assertEqual(current["metadata"]["status"], "completed")

    def test_project_detail_has_no_false_eta_or_hidden_score(self):
        inbox_id = self.client.post("/api/inbox", json={"text": "Подать отчёт"}).json()["id"]
        project = self.client.post(f"/api/inbox/{inbox_id}/process", json={
            "outcome": "project", "area": "work", "title": "Подать отчёт", "project_outcome": "Отчёт принят", "first_action": "Написать отчёт"
        }).json()
        payload = self.client.get(f"/api/projects/{project['id']}").json()
        self.assertIn("expected_result", payload)
        self.assertNotIn("score", payload)
        self.assertEqual(payload["progress"]["kind"], "tickets")

    def test_daily_review_persists_user_selected_focus_in_russian(self):
        inbox_id = self.client.post("/api/inbox", json={"text": "Подать отчёт"}).json()["id"]
        ticket = self.client.post(f"/api/inbox/{inbox_id}/process", json={"outcome": "ticket", "area": "work", "title": "Подать отчёт"}).json()
        response = self.client.post("/api/reviews/daily", json={"main_focus": [ticket["id"]], "risks": ["Нет ответа"]})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Главный фокус", response.json()["body"])
        self.assertIn(ticket["id"], response.json()["body"])

    def test_ticket_detail_includes_contextual_priority(self):
        inbox_id = self.client.post("/api/inbox", json={"text": "Подать отчёт"}).json()["id"]
        ticket = self.client.post(f"/api/inbox/{inbox_id}/process", json={"outcome": "ticket", "area": "work", "title": "Подать отчёт"}).json()
        response = self.client.get(f"/api/tickets/{ticket['id']}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("priority", response.json())

    def test_shell_loads_developer_inspector_and_marked_component(self):
        self.assertIn("/assets/developer.js", self.client.get("/").text)
        source = (Path(__file__).parents[1] / "danos" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('data-dev-component="TodayTicketCard"', source)

    def test_developer_request_keeps_personal_payload_out_of_session(self):
        response = self.client.post("/dev/sessions", json={
            "instruction": "Сделай карточку компактнее",
            "ui_context": {"route": "#today", "dom_summary": "<article>Private title</article>"},
        })
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("Private title", response.json()["ui_context"]["dom_summary"])


if __name__ == "__main__":
    unittest.main()
