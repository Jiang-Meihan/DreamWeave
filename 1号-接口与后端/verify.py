import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from park_data import load_map, read_json
from service import ApiError, recommend

ROOT = Path(__file__).resolve().parent
MAP = ROOT / "data" / "demo_mini_map.json"
OPS = ROOT / "data" / "demo_mini_normal_day.json"


def payload(**changes):
    return {
        "startNodeId": "entrance_main",
        "entryTime": "2026-12-05T10:00:00+08:00",
        "preferredIpIds": [],
        "selectedAttractionIds": [],
        "mustPlayIds": ["roller_coaster", "space_ride"],
        "timeBudgetMinutes": 120,
        **changes,
    }


CASES = [
    ("01_two_required", payload(), 200, 67),
    ("02_ip_only", payload(mustPlayIds=[], preferredIpIds=["space"]), 200, 35),
    ("03_all_selected", payload(mustPlayIds=[], selectedAttractionIds=["roller_coaster", "space_ride"]), 200, 67),
    ("04_budget_no_route", payload(mustPlayIds=[], selectedAttractionIds=["roller_coaster", "space_ride"],
                                  timeBudgetMinutes=40), 200, "NO_FEASIBLE_ROUTE"),
    ("05_invalid_budget", payload(timeBudgetMinutes=0), 400, "INVALID_INPUT"),
    ("06_outside_hours", payload(entryTime="2026-12-05T19:30:00+08:00"), 400, "ENTRY_TIME_OUT_OF_RANGE"),
]


class ServiceTests(unittest.TestCase):
    def assert_response(self, status, body, expected_status, expected):
        self.assertEqual(status, expected_status)
        if status != 200:
            self.assertEqual(body["error"]["code"], expected)
        elif isinstance(expected, int):
            self.assertEqual(body["routes"][0]["totalMinutes"], expected)
        else:
            self.assertEqual(body["routes"], [])
            self.assertIn(expected, [warning["code"] for warning in body["warnings"]])

    def test_fixed_examples(self):
        park_map = load_map(MAP)
        for name, request, status, expected in CASES:
            with self.subTest(name=name):
                actual_status, body = call_service(request, park_map)
                self.assert_response(actual_status, body, status, expected)

    def test_wait_uses_arrival_slot(self):
        request = payload(entryTime="2026-12-05T11:48:00+08:00", mustPlayIds=["space_ride"])
        route = recommend(request, load_map(MAP), OPS)["routes"][0]
        self.assertEqual(route["stops"][0]["arrivalTime"], "2026-12-05T12:00:00+08:00")
        self.assertEqual(route["stops"][0]["waitMinutes"], 35)
        self.assertEqual(route["totalMinutes"], 55)

    def test_data_refresh_and_closure(self):
        park_map = load_map(MAP)
        request = payload(mustPlayIds=[], selectedAttractionIds=["roller_coaster", "space_ride"])
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "operations.json"
            data = read_json(OPS)
            file.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(recommend(request, park_map, file)["routes"][0]["totalMinutes"], 67)
            for slot in data["timeSlots"]:
                slot["attractions"][0].update(status="CLOSED", waitMinutes=None)
            data["updatedAt"] = "2026-12-05T09:59:00+08:00"
            file.write_text(json.dumps(data), encoding="utf-8")
            result = recommend(request, park_map, file)
            self.assertEqual(result["routes"], [])
            self.assertEqual(result["waitTimesUpdatedAt"], data["updatedAt"])
            self.assertEqual(result["warnings"], [
                {"code": "ATTRACTION_CLOSED", "attractionId": "roller_coaster"},
                {"code": "NO_FEASIBLE_ROUTE"}
            ])
            optional = recommend(payload(mustPlayIds=["space_ride"],
                                        selectedAttractionIds=["roller_coaster"]), park_map, file)
            self.assertEqual(optional["routes"][0]["totalMinutes"], 35)
            mandatory = recommend(payload(), park_map, file)
            self.assertEqual(mandatory["warnings"][0]["code"], "MUST_PLAY_CLOSED")

    def test_module_contract(self):
        seen = []

        def fake_team_planner(park_map, operations, request):
            seen.append((park_map["nodes"][0]["nodeId"], operations["scenarioId"],
                         request["requiredAttractionIds"]))
            return ["space_ride", "roller_coaster"]

        result = recommend(payload(), load_map(MAP), OPS, fake_team_planner)
        self.assertEqual(seen, [("entrance_main", "mini_normal_day", ["roller_coaster", "space_ride"])])
        self.assertEqual(result["routes"][0]["stops"][0]["attractionId"], "space_ride")
        self.assertEqual(result["routes"][0]["totalMinutes"], 67)

    def test_missing_operations(self):
        status, body = call_service(payload(), load_map(MAP), OPS.with_suffix(".missing"))
        self.assert_response(status, body, 503, "OPERATIONS_UNAVAILABLE")


class HttpTests(ServiceTests):
    def test_http(self):
        from app import create_app

        client = create_app(MAP, OPS).test_client()
        self.assertEqual(client.get("/api/v1/map").json, load_map(MAP))
        endpoint = "/api/v1/route-recommendations"
        for name, request, status, expected in CASES:
            with self.subTest(name=name):
                response = client.post(endpoint, json=request)
                self.assert_response(response.status_code, response.json, status, expected)
        self.assertEqual(client.post(endpoint, data="{", content_type="application/json").status_code, 400)


def call_service(request, park_map, operations=OPS):
    try:
        return 200, recommend(request, park_map, operations)
    except ApiError as error:
        return error.status, error.body


def write_examples():
    folder = ROOT / "examples"
    folder.mkdir(exist_ok=True)
    park_map = load_map(MAP)
    for name, request, _, _ in CASES:
        status, response = call_service(request, park_map)
        for label, value in (("request", request), ("response", {"status": status, "body": response})):
            (folder / f"{name}.{label}.json").write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--service-only", action="store_true")
    parser.add_argument("--write-examples", action="store_true")
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ServiceTests if args.service_only else HttpTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful() and args.write_examples:
        write_examples()
    raise SystemExit(not result.wasSuccessful())
