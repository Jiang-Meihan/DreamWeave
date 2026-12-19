import hashlib
import json
import pickle
import re
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import numpy as np
from flask import Flask, jsonify, request
import requests

from algorithms.sa_mlp import Network, search as search_mlp
from calculate_wait_times import (
    SGT,
    load_forecast_model,
    minute_curve,
    forecast,
    normalize_ride,
)
from rules.data_loader import load_park_map
from rules.route_cost import Park, Problem
from rules.route_rules import (
    ENTRANCE,
    MODES,
    OPEN_TIME,
    RELAXED_OPTIONAL_WAIT,
    clock_text,
    minutes,
    select_candidates,
    valid_visit,
)

OUTPUT = Path(__file__).resolve().parent / "output"
DEMO_SEED = 2026
GUIDANCE_MODEL_GIT_BLOB = "3d8cc592f98b4b1173dd4d77a724169c7f32d171"

FIRST_HOLIDAY_YEAR = 2023
LAST_HOLIDAY_YEAR = 2027

# Official Singapore public holidays for automatic visit-date classification.
SG_PUBLIC_HOLIDAYS = {
    # 2023
    "2023-01-01": "New Year's Day",
    "2023-01-02": "New Year's Day (Observed)",
    "2023-01-22": "Chinese New Year",
    "2023-01-23": "Chinese New Year",
    "2023-01-24": "Chinese New Year (Observed)",
    "2023-04-07": "Good Friday",
    "2023-04-22": "Hari Raya Puasa",
    "2023-05-01": "Labour Day",
    "2023-06-02": "Vesak Day",
    "2023-06-29": "Hari Raya Haji",
    "2023-08-09": "National Day",
    "2023-09-01": "Polling Day",
    "2023-11-12": "Deepavali",
    "2023-11-13": "Deepavali (Observed)",
    "2023-12-25": "Christmas Day",
    # 2024
    "2024-01-01": "New Year's Day",
    "2024-02-10": "Chinese New Year",
    "2024-02-11": "Chinese New Year",
    "2024-02-12": "Chinese New Year (Observed)",
    "2024-03-29": "Good Friday",
    "2024-04-10": "Hari Raya Puasa",
    "2024-05-01": "Labour Day",
    "2024-05-22": "Vesak Day",
    "2024-06-17": "Hari Raya Haji",
    "2024-08-09": "National Day",
    "2024-10-31": "Deepavali",
    "2024-12-25": "Christmas Day",
    # 2025
    "2025-01-01": "New Year's Day",
    "2025-01-29": "Chinese New Year",
    "2025-01-30": "Chinese New Year",
    "2025-03-31": "Hari Raya Puasa",
    "2025-04-18": "Good Friday",
    "2025-05-01": "Labour Day",
    "2025-05-12": "Vesak Day",
    "2025-06-07": "Hari Raya Haji",
    "2025-08-09": "National Day",
    "2025-10-20": "Deepavali",
    "2025-12-25": "Christmas Day",
    # 2026
    "2026-01-01": "New Year's Day",
    "2026-02-17": "Chinese New Year",
    "2026-02-18": "Chinese New Year",
    "2026-03-21": "Hari Raya Puasa",
    "2026-04-03": "Good Friday",
    "2026-05-01": "Labour Day",
    "2026-05-27": "Hari Raya Haji",
    "2026-05-31": "Vesak Day",
    "2026-06-01": "Vesak Day (Observed)",
    "2026-08-09": "National Day",
    "2026-08-10": "National Day (Observed)",
    "2026-11-08": "Deepavali",
    "2026-11-09": "Deepavali (Observed)",
    "2026-12-25": "Christmas Day",
    # 2027: https://www.mom.gov.sg/newsroom/press-releases/2026/0618-public-holidays-for-2027
    "2027-01-01": "New Year's Day",
    "2027-02-06": "Chinese New Year",
    "2027-02-07": "Chinese New Year",
    "2027-02-08": "Chinese New Year (Observed)",
    "2027-03-10": "Hari Raya Puasa",
    "2027-03-26": "Good Friday",
    "2027-05-01": "Labour Day",
    "2027-05-17": "Hari Raya Haji",
    "2027-05-20": "Vesak Day",
    "2027-08-09": "National Day",
    "2027-10-28": "Deepavali",
    "2027-12-25": "Christmas Day",
}

WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def classify_visit_date(date_text):
    """Automatically classify YYYY-MM-DD using Singapore public holidays and day of week."""
    if not date_text:
        d = datetime.now(SGT).date()
    else:
        if not isinstance(date_text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
            raise ValueError("Use YYYY-MM-DD for visitDate.")
        d = date.fromisoformat(date_text)
    if not FIRST_HOLIDAY_YEAR <= d.year <= LAST_HOLIDAY_YEAR:
        raise ValueError(
            f"Choose a visit date from {FIRST_HOLIDAY_YEAR} through {LAST_HOLIDAY_YEAR}."
        )
    iso = d.isoformat()
    dow = d.weekday()  # 0=Mon .. 6=Sun
    holiday_name = SG_PUBLIC_HOLIDAYS.get(iso)
    if holiday_name:
        return {
            "visitDate": iso,
            "dayCode": 7,
            "dayType": "public_holiday",
            "dayTypeLabel": f"Public Holiday ({holiday_name})",
            "weekdayName": WEEKDAY_NAMES[dow],
            "holidayName": holiday_name,
        }
    if dow >= 5:
        return {
            "visitDate": iso,
            "dayCode": dow,
            "dayType": "weekend",
            "dayTypeLabel": f"Weekend ({WEEKDAY_NAMES[dow]})",
            "weekdayName": WEEKDAY_NAMES[dow],
            "holidayName": None,
        }
    return {
        "visitDate": iso,
        "dayCode": dow,
        "dayType": "weekday",
        "dayTypeLabel": f"Weekday ({WEEKDAY_NAMES[dow]})",
        "weekdayName": WEEKDAY_NAMES[dow],
        "holidayName": None,
    }


@lru_cache(maxsize=1)
def park_data():
    raw = load_park_map()
    closed = read_closed_ids()
    return raw, Park(raw), closed


def read_closed_ids():
    with (OUTPUT / "ride_closure.json").open(encoding="utf-8") as stream:
        scenario = json.load(stream)
    return frozenset(
        item["attractionId"] for item in scenario["attractions"] if item["status"] == "CLOSED"
    )


@lru_cache(maxsize=1)
def forecast_base():
    base, rho = load_forecast_model()
    return base, rho


@lru_cache(maxsize=1)
def mlp_network():
    blob = (OUTPUT / "guidance_models.pkl").read_bytes()
    header = f"blob {len(blob)}".encode("ascii") + bytes([0])
    if hashlib.sha1(header + blob).hexdigest() != GUIDANCE_MODEL_GIT_BLOB:
        raise ValueError("Guidance model artifact does not match the reviewed Git revision.")
    _, mlp_model = pickle.loads(blob)
    return Network(mlp_model)


def get_live_data(day_info):
    """Fetch actual posted standby waits only for today's visit during park hours."""
    now = datetime.now(SGT)
    minute = now.hour * 60 + now.minute
    if day_info["visitDate"] != now.date().isoformat() or not 600 <= minute < 1200:
        return None
    # WaitTimeReport uses this same live data provider. Unlike hourly averages,
    # these observations contain the actual posted queue and its update time.
    url = "https://api.themeparks.wiki/v1/entity/f95d7f76-2024-4510-b799-26e122d0e448/live"
    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError):
        return None


def build_wait_curve(park, day_info, live_data=None):
    """Use the existing validated forecast with fresh same-day observations."""
    base, rho = forecast_base()
    profile = base[day_info["dayCode"]]
    now = datetime.now(SGT)
    minute = now.hour * 60 + now.minute
    if day_info["visitDate"] != now.date().isoformat() or not 600 <= minute < 1200:
        return minute_curve(profile), "historical_day_type_profile"
    if not isinstance(live_data, dict) or not isinstance(live_data.get("liveData"), list):
        return minute_curve(profile), "historical_day_type_profile"

    # Match park attractions by normalized name, ignoring shows and closed rides.
    ride_index = {normalize_ride(name): i for i, name in enumerate(park.names[:14])}
    released = np.full((14, 21), np.nan)
    latest = {}
    for ride in live_data["liveData"]:
        try:
            if ride["entityType"] != "ATTRACTION" or ride["status"] != "OPERATING":
                continue
            i = ride_index.get(normalize_ride(ride["name"]))
            wait = ride["queue"]["STANDBY"]["waitTime"]
            stamp = datetime.fromisoformat(ride["lastUpdated"].replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                continue
            stamp = stamp.astimezone(SGT)
            age = (now - stamp).total_seconds()
            observed_minute = stamp.hour * 60 + stamp.minute
            # Reject stale, future, previous-day, negative and missing observations.
            if (i is None or type(wait) is not int or wait < 0
                    or not 0 <= age <= 1800 or stamp.date() != now.date()
                    or not 600 <= observed_minute < 1200):
                continue
            slot = (observed_minute - 600) // 30
            if i not in latest or stamp > latest[i][0]:
                latest[i] = (stamp, slot, wait)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue

    if not latest:
        return minute_curve(profile), "historical_day_type_profile"
    for i, (_, slot, wait) in latest.items():
        released[i, slot] = wait
    # Only already observed slots are released. The existing forecast() applies
    # the learned rho to the residual and clips the estimate to 0–180 minutes.
    k = max(slot for _, slot, _ in latest.values()) + 1
    points = forecast(profile, released[:, :k], rho, k)
    return minute_curve(points), "dynamic_live_observations"


def format_route(problem, route, status):
    """Evaluate route strictly via Problem methods and emit complete backend metrics."""
    available_minutes = problem.end - problem.now
    payload = {
        "mode": problem.mode,
        "status": status,
        "attractionIds": [],
        "totalAttractions": 0,
        "requiredCompleted": 0,
        "requiredTotal": len(problem.req),
        "additionalAttractions": 0,
        "totalMinutes": None,
        "totalVisitingMinutes": None,
        "totalWaitingMinutes": None,
        "totalWalkingMinutes": None,
        "zoneReentries": None,
        "totalWaitingAndWalkingMinutes": None,
        "totalExperienceMinutes": None,
        "totalRestMinutes": None,
        "estimatedFinishTime": None,
        "availableMinutes": available_minutes,
        "remainingAvailableMinutes": None,
        "stops": [],
    }
    if route is None:
        return payload

    park = problem.park
    finish_total = problem.evaluate(route)
    if finish_total is None:
        payload["status"] = "SEARCH_FAILED"
        return payload

    now, origin, rest = problem.now, problem.origin, problem.first_rest
    total_walk = 0
    total_wait = 0
    total_exp = 0
    total_rest = 0

    for order, project in enumerate(route, start=1):
        rest_start = now
        departure = now + rest
        walk = int(park.walk[origin, project])
        arrival = departure + walk
        wait = int(problem.wait[origin][project][departure - OPEN_TIME])
        finish = int(problem.step(origin, project, now, rest))
        exp = finish - arrival - wait
        node = park.nodes[project]

        total_rest += rest
        total_walk += walk
        total_wait += wait
        total_exp += exp

        payload["stops"].append(
            {
                "stopOrder": order,
                "attractionId": park.ids[project],
                "nameEn": node["nameEn"],
                "nodeType": node["nodeType"],
                "isRequired": project in problem.req,
                "restMinutes": rest,
                "restStartTime": clock_text(rest_start) if rest > 0 else None,
                "restEndTime": clock_text(departure) if rest > 0 else None,
                "walkStartTime": clock_text(departure),
                "walkEndTime": clock_text(arrival),
                "walkMinutes": walk,
                "arrivalTime": clock_text(arrival),
                "waitMinutes": wait,
                "startTime": clock_text(arrival + wait),
                "experienceMinutes": exp,
                "rideMinutes": exp,
                "departureTime": clock_text(finish),
            }
        )
        now, origin, rest = finish, project, problem.rest

    burden_val = int(problem.burden(route))
    total_visiting = now - problem.now
    req_done = len(problem.req & set(route))

    payload["attractionIds"] = [s["attractionId"] for s in payload["stops"]]
    payload["totalAttractions"] = len(payload["stops"])
    payload["requiredCompleted"] = req_done
    payload["additionalAttractions"] = len(payload["stops"]) - req_done
    payload["totalMinutes"] = total_visiting
    payload["totalVisitingMinutes"] = total_visiting
    payload["totalWaitingMinutes"] = total_wait
    payload["totalWalkingMinutes"] = total_walk
    payload["zoneReentries"] = park.zone_reentries(route)
    payload["totalWaitingAndWalkingMinutes"] = burden_val
    payload["totalExperienceMinutes"] = total_exp
    payload["totalRestMinutes"] = total_rest
    payload["estimatedFinishTime"] = clock_text(now)
    payload["remainingAvailableMinutes"] = problem.end - now
    return payload


def create_app():
    app = Flask(__name__, static_folder="web", static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 16384

    def error(code, message, status):
        return jsonify(error={"code": code, "message": message}), status

    @app.errorhandler(413)
    def too_large(_exc):
        return error("INVALID_INPUT", "Request is too large.", 400)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/v1/map")
    def map_endpoint():
        return jsonify(park_data()[0])

    @app.get("/api/v1/day-type")
    def day_type_endpoint():
        raw_date = request.args.get("date")
        try:
            info = classify_visit_date(raw_date)
        except ValueError as exc:
            return error("INVALID_DATE", str(exc), 400)
        return jsonify(info)

    @app.post("/api/v1/route-recommendations")
    def recommend():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error("INVALID_INPUT", "Expected a JSON object.", 400)

        visit_date_raw = data.get("visitDate")
        selected_mode = data.get("mode", "full")
        closure = data.get("simulateClosure", False)
        start, end = data.get("startTime"), data.get("endTime")
        must = data.get("mustPlayIds")

        try:
            day_info = classify_visit_date(visit_date_raw)
        except ValueError as exc:
            return error("INVALID_DATE", str(exc), 400)

        if selected_mode not in MODES or type(closure) is not bool:
            return error("INVALID_INPUT", "Invalid visiting mode or closure setting.", 400)
        if not all(isinstance(t, str) and re.fullmatch(r"[0-9]{2}:[0-9]{2}", t) for t in (start, end)):
            return error("INVALID_TIME", "Use HH:MM for both visit times.", 400)
        try:
            start_min, end_min = minutes(start), minutes(end)
        except ValueError:
            return error("INVALID_TIME", "Enter valid visit times.", 400)
        if not valid_visit(start_min, end_min):
            return error("INVALID_TIME", "Visit time must be within 10:00–20:00.", 400)

        _, park, closure_ids = park_data()
        indices = {project: i for i, project in enumerate(park.ids)}
        if (
            not isinstance(must, list)
            or not must
            or not all(isinstance(project, str) and project in indices for project in must)
        ):
            return error("INVALID_MUST_PLAY", "Select at least one valid must-play attraction or show.", 400)

        selected = {indices[i] for i in must}
        closed_ids = closure_ids if closure else frozenset()
        closed = {indices[i] for i in closed_ids}
        blocked = selected & closed
        warnings = [{"code": "MUST_PLAY_CLOSED", "attractionId": park.ids[i]} for i in sorted(blocked)]

        wait_source = "historical_day_type_profile"
        if blocked:
            routes = [
                format_route(
                    Problem(park, ([], [], None), start_min, end_min, park.entrance, selected, (), mode),
                    None,
                    "NO_FEASIBLE_ROUTE",
                )
                for mode in ("full", "relaxed")
            ]
        else:
            try:
                curve, wait_source = build_wait_curve(park, day_info, get_live_data(day_info))
                tables = park.tables(curve)
                nn = mlp_network()
            except (OSError, ValueError, ImportError, pickle.PickleError, EOFError):
                app.logger.exception("Final SA+MLP model data could not be loaded")
                return error("MODEL_UNAVAILABLE", "The SA + MLP guidance model could not be loaded.", 503)

            routes = []
            for mode in ("full", "relaxed"):
                candidates = select_candidates(mode, selected, closed, [], curve, start_min)
                problem = Problem(
                    park, tables, start_min, end_min, park.entrance, selected, candidates, mode
                )
                route = search_mlp(problem, curve, DEMO_SEED, nn)
                routes.append(format_route(problem, route, "OK" if route else "SEARCH_FAILED"))

        return jsonify(
            startNodeId=ENTRANCE,
            visitDate=day_info["visitDate"],
            dayCode=day_info["dayCode"],
            dayType=day_info["dayType"],
            dayTypeLabel=day_info["dayTypeLabel"],
            algorithm="sa_mlp",
            algorithmLabel="SA + MLP",
            selectedMode=selected_mode,
            startTime=start,
            endTime=end,
            relaxedOptionalWaitLimit=RELAXED_OPTIONAL_WAIT,
            simulateClosure=closure,
            closedAttractionIds=sorted(closed_ids),
            waitTimeSource=wait_source,
            routes=routes,
            warnings=warnings,
        )

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
