import unittest

from app import create_app


class FinalPlannerWebTest(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()
        self.payload = dict(
            visitDate="2026-12-16",  # Wednesday (Weekday)
            startTime="10:00",
            endTime="16:00",
            mode="full",
            mustPlayIds=["revenge_of_the_mummy", "waterworld"],
            simulateClosure=False,
        )

    def recommend(self, **changes):
        return self.client.post("/api/v1/route-recommendations", json={**self.payload, **changes})

    def test_home_map_and_day_type(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/static/planner.js").status_code, 200)
        self.assertEqual(self.client.get("/static/uss_park_bg.jpg").status_code, 200)
        park = self.client.get("/api/v1/map").get_json()
        self.assertEqual(park["parkId"], "universal_studios_singapore")

        wd = self.client.get("/api/v1/day-type?date=2026-12-16").get_json()
        we = self.client.get("/api/v1/day-type?date=2026-12-13").get_json()
        ph = self.client.get("/api/v1/day-type?date=2026-12-25").get_json()
        self.assertEqual(wd["dayType"], "weekday")
        self.assertEqual(we["dayType"], "weekend")
        self.assertEqual(ph["dayType"], "public_holiday")
        self.assertEqual(ph["dayCode"], 7)

    def test_public_holiday_calendar_coverage(self):
        for day in ("2027-02-08", "2027-08-09"):
            with self.subTest(day=day):
                result = self.client.get(f"/api/v1/day-type?date={day}")
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.get_json()["dayType"], "public_holiday")

        result = self.client.get("/api/v1/day-type?date=2027-01-04")
        self.assertEqual(result.get_json()["dayType"], "weekday")

        for day in ("2022-12-31", "2028-01-01"):
            with self.subTest(day=day):
                for result in (
                    self.client.get(f"/api/v1/day-type?date={day}"),
                    self.recommend(visitDate=day),
                ):
                    self.assertEqual(result.status_code, 400)
                    self.assertEqual(result.get_json()["error"]["code"], "INVALID_DATE")

    def test_sa_mlp_full_and_relaxed_metrics(self):
        resp = self.recommend()
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertEqual(body["algorithm"], "sa_mlp")
        self.assertEqual(body["dayType"], "weekday")
        self.assertEqual([r["mode"] for r in body["routes"]], ["full", "relaxed"])
        for r in body["routes"]:
            self.assertEqual(r["status"], "OK")
            self.assertEqual(r["requiredCompleted"], 2)
            self.assertEqual(r["totalAttractions"], r["requiredCompleted"] + r["additionalAttractions"])
            self.assertEqual(
                r["totalWaitingAndWalkingMinutes"],
                r["totalWaitingMinutes"] + r["totalWalkingMinutes"],
            )
            self.assertEqual(
                r["totalVisitingMinutes"],
                r["totalWaitingMinutes"]
                + r["totalWalkingMinutes"]
                + r["totalExperienceMinutes"]
                + r["totalRestMinutes"],
            )
            self.assertEqual(
                r["totalVisitingMinutes"] + r["remainingAvailableMinutes"],
                r["availableMinutes"],
            )

    def test_required_closure(self):
        resp = self.recommend(mustPlayIds=["transformers"], simulateClosure=True)
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertIn({"code": "MUST_PLAY_CLOSED", "attractionId": "transformers"}, body["warnings"])
        self.assertTrue(all(r["status"] == "NO_FEASIBLE_ROUTE" for r in body["routes"]))

    def test_invalid_date_and_time(self):
        self.assertEqual(self.recommend(visitDate="invalid-date").status_code, 400)
        self.assertEqual(self.recommend(startTime="09:00", endTime="12:00").status_code, 400)


if __name__ == "__main__":
    unittest.main()
