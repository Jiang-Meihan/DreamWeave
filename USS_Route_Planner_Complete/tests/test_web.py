import unittest
from unittest.mock import patch

from app import create_app, search_failure_status


class PlannerWebTest(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()
        self.payload = dict(dayType="weekday", startTime="10:00", endTime="19:00",
                            mustPlayIds=["revenge_of_the_mummy"])

    def recommend(self, **changes):
        return self.client.post("/api/v1/route-recommendations",
                                json={**self.payload, **changes})

    def test_home_and_map(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/static/planner.js").status_code, 200)
        park = self.client.get("/api/v1/map").get_json()
        self.assertEqual(park["parkId"], "universal_studios_singapore")

    def test_all_searches_and_both_modes(self):
        for algorithm in ("sa", "sa_dt", "sa_mlp"):
            with self.subTest(algorithm=algorithm):
                response = self.recommend(algorithm=algorithm)
                self.assertEqual(response.status_code, 200)
                body = response.get_json()
                self.assertEqual(body["algorithm"], algorithm)
                self.assertEqual([r["mode"] for r in body["routes"]], ["relaxed", "full"])
                for route in body["routes"]:
                    self.assertEqual(route["status"], "OK")
                    self.assertIn("revenge_of_the_mummy", route["attractionIds"])
                    self.assertLessEqual(route["totalMinutes"], 540)
                    keys = ("walkMinutes", "waitMinutes", "rideMinutes", "restMinutes")
                    self.assertEqual(route["totalMinutes"],
                                     sum(s[k] for s in route["stops"] for k in keys))

    def test_required_closure(self):
        response = self.recommend(algorithm="sa_mlp", mustPlayIds=["transformers"],
                                  simulateClosure=True)
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertIn({"code": "MUST_PLAY_CLOSED", "attractionId": "transformers"},
                      body["warnings"])
        self.assertTrue(all(r["status"] == "NO_FEASIBLE_ROUTE" for r in body["routes"]))

    def test_search_failure_requires_exhaustion_to_report_infeasible(self):
        problem = object()
        cases = [((None, False), "NO_FEASIBLE_ROUTE"),
                 ((None, True), "SEARCH_FAILED"),
                 (((1, 2), False), "SEARCH_FAILED")]
        for outcome, expected in cases:
            with self.subTest(outcome=outcome):
                with patch("app.check_feasibility", return_value=outcome) as check:
                    self.assertEqual(search_failure_status(problem), expected)
                    check.assert_called_once_with(problem)

    def test_invalid_algorithm(self):
        self.assertEqual(self.recommend(algorithm="unknown").status_code, 400)
