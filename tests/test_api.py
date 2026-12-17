from pathlib import Path
import tempfile
import unittest
from fastapi.testclient import TestClient

from momentum_cruncher.api import create_app
from momentum_cruncher.storage import RunStore
from tests.test_excel_export import make_sample_records, make_sample_summary


class TestFastAPIEndpoints(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"
        self.export_dir = Path(self.tmpdir.name) / "exports"
        store = RunStore(self.db_path)
        store.save_run(make_sample_summary(), make_sample_records())
        self.app = create_app(db_path=self.db_path, export_dir=self.export_dir)
        self.client = TestClient(self.app)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_health_and_dashboard_html(self):
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.json()["status"], "ok")

        r_home = self.client.get("/")
        self.assertEqual(r_home.status_code, 200)
        self.assertIn("Momentum Trading Data Cruncher", r_home.text)

    def test_runs_and_exports(self):
        r_list = self.client.get("/api/runs")
        self.assertEqual(r_list.status_code, 200)
        self.assertEqual(len(r_list.json()["runs"]), 1)

        r_latest = self.client.get("/api/runs/latest")
        self.assertEqual(r_latest.status_code, 200)
        self.assertEqual(r_latest.json()["summary"]["run_id"], "testrun01")
        self.assertEqual(len(r_latest.json()["stocks"]), 2)

        r_xlsx = self.client.get("/api/runs/testrun01/export/excel")
        self.assertEqual(r_xlsx.status_code, 200)
        self.assertIn("spreadsheetml", r_xlsx.headers["content-type"])

        r_csv = self.client.get("/api/runs/testrun01/export/csv")
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("BEL", r_csv.text)

    def test_trade_plan_simulator_validation(self):
        r_ok = self.client.post(
            "/api/trade-plan/simulate",
            json={
                "capital": 1_000_000,
                "risk_pct": 0.01,
                "max_pos_pct": 0.20,
                "entry_pivot": 500,
                "stop_loss": 470,
            },
        )
        self.assertEqual(r_ok.status_code, 200)
        data = r_ok.json()
        self.assertEqual(data["recommended_shares"], 333)
        self.assertEqual(data["target_2r"], 560.0)

        r_bad = self.client.post(
            "/api/trade-plan/simulate",
            json={
                "capital": 1_000_000,
                "risk_pct": 0.01,
                "max_pos_pct": 0.20,
                "entry_pivot": 500,
                "stop_loss": 510,
            },
        )
        self.assertEqual(r_bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
