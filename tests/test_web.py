import unittest

from fastapi.testclient import TestClient

from ccsim.web import app


class WebApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_homepage_and_api_docs_are_served(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 200)

    def test_compare_run_returns_metrics_and_event_logs(self):
        response = self.client.post("/api/simulate", json={
            "algorithm": "compare",
            "scenario": "single-loss",
            "packet_count": 30,
            "seed": 7,
        })
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual([result["algorithm"] for result in results], ["tahoe", "reno"])
        for result in results:
            self.assertEqual(result["delivered_packets"], 30)
            self.assertGreater(result["completion_time_ms"], 0)
            self.assertTrue(any(row["event"] == "fast_retransmit" for row in result["rows"]))

    def test_request_limits_are_validated(self):
        response = self.client.post("/api/simulate", json={"packet_count": 501})
        self.assertEqual(response.status_code, 422)

    def test_unknown_parameter_is_rejected_instead_of_ignored(self):
        response = self.client.post("/api/simulate", json={
            "algorithm": "compare",
            "scenario": "single-loss",
            "packets": 999999,
            "seed": 7,
        })
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
