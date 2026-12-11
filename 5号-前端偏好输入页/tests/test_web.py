import unittest

from app import create_app


class PlannerWebTest(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()
        self.payload = dict(dayType="weekday", startTime="10:00", endTime="16:00",
                            mustPlayIds=["revenge_of_the_mummy"])

    def recommend(self, **changes):
        return self.client.post("/api/v1/route-recommendations",
                                json={**self.payload, **changes})

    def test_pages_and_both_modes(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/static/planner.js").status_code, 200)
        park = self.client.get("/api/v1/map").get_json()
        self.assertEqual(park["parkId"], "universal_studios_singapore")
        response = self.recommend()
        self.assertEqual(response.status_code, 200)
        routes = response.get_json()["routes"]
        self.assertEqual([route["mode"] for route in routes], ["relaxed", "full"])
        for route in routes:
            self.assertEqual(route["status"], "OK")
            self.assertIn("revenge_of_the_mummy", route["attractionIds"])
            self.assertLessEqual(route["totalMinutes"], 360)
            fields = ("walkMinutes", "waitMinutes", "rideMinutes", "restMinutes")
            self.assertEqual(route["totalMinutes"],
                             sum(stop[f] for stop in route["stops"] for f in fields))

    def test_required_closure_is_distinguished_from_search_failure(self):
        response = self.recommend(mustPlayIds=["transformers"], simulateClosure=True)
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertIn({"code": "MUST_PLAY_CLOSED", "attractionId": "transformers"},
                      body["warnings"])
        self.assertTrue(all(r["status"] == "NO_FEASIBLE_ROUTE" for r in body["routes"]))

    def test_invalid_request(self):
        for change in ({"mustPlayIds": []}, {"startTime": "18:00", "endTime": "11:00"},
                       {"dayType": "invalid"}, {"mustPlayIds": ["unknown"]}):
            with self.subTest(change=change):
                self.assertEqual(self.recommend(**change).status_code, 400)


if __name__ == "__main__":
    unittest.main()
