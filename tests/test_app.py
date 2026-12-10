import json
import re
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

from savings import create_app, db


class AppTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.config = {
            "TESTING": True,
            "DATABASE": str(Path(temporary.name) / "test.sqlite3"),
            "SECRET_KEY": "test-key",
        }
        self.app = create_app(self.config)
        self.client = self.app.test_client()
        self.form = {
            "name": "Резерв <b>тест</b>",
            "target": "120000",
            "initial": "0",
            "contribution": "10000",
            "rate": "0",
            "months": "12",
        }

    def csrf(self, client=None):
        client = client or self.client
        client.get("/")
        with client.session_transaction() as browser_session:
            return browser_session["_csrf"]

    def post(self, endpoint="/calculate", **values):
        return self.client.post(endpoint, data={**self.form, "_csrf": self.csrf(), **values})

    def saved_id(self):
        response = self.post(action="save")
        self.assertEqual(response.status_code, 303)
        return int(re.search(r"scenario=(\d+)", response.headers["Location"]).group(1))

    def test_first_visit_seeds_data_and_chart_uses_database(self):
        first = self.client.get("/").get_data(as_text=True)
        self.assertEqual(first.count('class="card goal-card"'), 3)
        self.assertIn("Учебный сценарий", first)
        source = re.search(r'<script id="chart-data" type="application/json">(.*?)</script>', first)
        chart = json.loads(source.group(1))
        self.assertEqual([len(series["points"]) for series in chart["series"]], [13, 25, 19])
        self.assertEqual(chart["series"][0]["points"][-1], 120000)
        self.assertIn("Помесячная таблица", first)
        runner = self.app.test_cli_runner()
        self.assertIn("Добавлено учебных сценариев: 0", runner.invoke(args=["seed-examples"]).output)

    def test_seed_command_is_idempotent_when_run_concurrently(self):
        def seed():
            with self.app.app_context():
                return db.seed_examples()

        with ThreadPoolExecutor(max_workers=4) as executor:
            counts = list(executor.map(lambda _: seed(), range(4)))
        self.assertEqual(sum(counts), 3)
        self.assertEqual(sorted(counts), [0, 0, 0, 3])
        with self.app.app_context():
            self.assertEqual(len(db.all_scenarios()), 3)

    def test_calculating_does_not_save_and_updates_result(self):
        response = self.post(action="calculate", mode="term")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("10\u202f000,00 ₽", page)
        self.assertIn("Необходимый взнос в месяц", page)
        with self.app.app_context():
            self.assertEqual(len(db.all_scenarios()), 3)

    def test_save_escapes_text_and_persists_after_reopening(self):
        scenario_id = self.saved_id()
        restarted = create_app(self.config).test_client()
        page = restarted.get(f"/?scenario={scenario_id}").get_data(as_text=True)
        self.assertIn("Резерв &lt;b&gt;тест&lt;/b&gt;", page)
        self.assertNotIn("Резерв <b>тест</b>", page)
        self.assertIn("120\u202f000,00 ₽", page)
        response = self.post(f"/scenarios/{scenario_id}/calculate", action="save", initial="150000")
        self.assertEqual(response.status_code, 303)
        reloaded = restarted.get(f"/?scenario={scenario_id}").get_data(as_text=True)
        self.assertIn("Цель уже достигнута", reloaded)

    def test_invalid_input_retains_previous_data(self):
        scenario_id = self.saved_id()
        invalid = self.post(f"/scenarios/{scenario_id}/calculate", action="save", months="0", rate="-1")
        self.assertEqual(invalid.status_code, 422)
        self.assertIn('id="error-months"', invalid.get_data(as_text=True))
        self.assertIn('id="error-rate"', invalid.get_data(as_text=True))
        with self.app.app_context():
            scenario = db.get_scenario(scenario_id)
            self.assertEqual(scenario.parameters.months, 12)
            self.assertEqual(scenario.parameters.rate, 0)

    def test_invalid_csrf_cannot_create_or_delete(self):
        scenario_id = self.saved_id()
        self.assertEqual(self.post(action="save", _csrf="bad").status_code, 400)
        self.assertEqual(self.client.post(f"/scenarios/{scenario_id}/delete").status_code, 400)
        with self.app.app_context():
            self.assertEqual(len(db.all_scenarios()), 4)
            self.assertIsNotNone(db.get_scenario(scenario_id))

    def test_delete_requires_confirmation_and_examples_do_not_reappear(self):
        token = self.csrf()
        with self.app.app_context():
            demo_id = db.all_scenarios()[0].id
        endpoint = f"/scenarios/{demo_id}/delete"
        self.assertIn("Удалить сценарий?", self.client.get(endpoint).get_data(as_text=True))
        self.assertEqual(self.client.get(f"/?scenario={demo_id}").status_code, 200)
        response = self.client.post(endpoint, data={"_csrf": token})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(urlparse(response.location).fragment, "goals")
        self.assertEqual(self.client.get(f"/?scenario={demo_id}").status_code, 404)
        self.assertEqual(self.client.get("/").get_data(as_text=True).count('class="card goal-card"'), 2)

    def test_comparison_supports_one_through_three_and_invalid_selections(self):
        scenario_id = self.saved_id()
        with self.app.app_context():
            ids = [scenario.id for scenario in db.all_scenarios()]
        for count in range(1, 4):
            request_path = "/?compare=1" + "".join(f"&compare_id={key}" for key in ids[:count])
            body = self.client.get(request_path).get_data(as_text=True)
            data = re.search(r'<script id="chart-data" type="application/json">(.*?)</script>', body)
            self.assertEqual(len(json.loads(data.group(1))["series"]), count)
        all_ids = "/?compare=1" + "".join(f"&compare_id={key}" for key in ids)
        self.assertIn("Выберите не более трёх сценариев.", self.client.get(all_ids).get_data(as_text=True))
        self.assertIn("Выберите хотя бы один сценарий", self.client.get("/?compare=1").get_data(as_text=True))
        self.assertIn("больше недоступен", self.client.get("/?compare=1&compare_id=999").get_data(as_text=True))
        self.assertNotIn('<script id="chart-data"', self.client.get(all_ids).get_data(as_text=True))
        self.assertIn(scenario_id, ids)

    def test_empty_state(self):
        app = create_app({**self.config, "AUTO_SEED": False})
        html = app.test_client().get("/").get_data(as_text=True)
        self.assertIn("Сценариев пока нет", html)
        self.assertIn("Сохраните сценарий", html)
        self.assertNotIn('<script id="chart-data"', html)
