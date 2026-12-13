"""Flask entry point for the Complete planner and its comparison demo."""
import hashlib
import pickle
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from flask import Flask, jsonify, request

from algorithms.dfs_pruning import search as exact_search
from algorithms.simulated_annealing import sa
from algorithms.sa_decision_tree import search as search_dt
from algorithms.sa_mlp import search as search_mlp
from calculate_wait_times import SimulationClock, random_day
from rules.data_loader import load_park_map
from rules.route_cost import Park, Problem
from rules.route_rules import ENTRANCE, MODES, OPEN_TIME, clock_text, minutes
from rules.route_rules import select_candidates, valid_visit

OUTPUT = Path(__file__).resolve().parent / "output"
DAY_GROUPS = {"weekday": (0, 1, 2, 3, 4), "weekend": (5, 6), "public_holiday": (7,)}
SEARCHES = {"sa": sa, "sa_dt": search_dt, "sa_mlp": search_mlp}
DEMO_SEED = 2026
RISK_MODEL_GIT_BLOB = "21aaf8fba76806eea185fad13c583e801185331e"


@lru_cache(maxsize=1)
def park_data():
    raw = load_park_map()
    closed = read_closed_ids()
    return raw, Park(raw), closed


def read_closed_ids():
    import json

    with (OUTPUT / "ride_closure.json").open(encoding="utf-8") as stream:
        scenario = json.load(stream)
    return frozenset(item["attractionId"] for item in scenario["attractions"]
                     if item["status"] == "CLOSED")


@lru_cache(maxsize=1)
def forecast_data():
    with np.load(OUTPUT / "forecast_model.npz", allow_pickle=False) as model:
        return model["base"], model["bank"], float(model["scale"]), float(model["rho"])


@lru_cache(maxsize=1)
def risk_tables():
    # This demo loads only the exact contributor-supplied artifact in Git.
    # A changed artifact must be reviewed and its Git blob ID updated before use.
    blob = (OUTPUT / "risk_models.pkl").read_bytes()
    header = f"blob {len(blob)}".encode("ascii") + bytes([0])
    if hashlib.sha1(header + blob).hexdigest() != RISK_MODEL_GIT_BLOB:
        raise ValueError("Risk model artifact does not match the reviewed Git revision.")
    _, _, tree, mlp = pickle.loads(blob)
    return {"sa_dt": tree, "sa_mlp": mlp}


def exact_status(problem):
    """没找到路线时，判断是“确认无解”还是“搜索没找到”。

    只用必玩项目做一次精确 DFS：额外项目只会更花时间，
    所以“必玩都排不下”等价于整个请求无解。
    """
    subset = tuple(i for i in problem.candidates if i in problem.req)
    if not subset:
        return "NO_FEASIBLE_ROUTE"
    check = Problem(problem.park, (problem.finish, problem.wait, problem.arrival),
                    problem.now, problem.end, problem.origin, problem.req,
                    subset, problem.mode)
    route, incomplete = exact_search(check)
    return "NO_FEASIBLE_ROUTE" if route is None and not incomplete else "SEARCH_FAILED"


def format_route(problem, route, status):
    payload = {"mode": problem.mode, "status": status, "attractionIds": [],
               "totalMinutes": None, "stops": []}
    if route is None:
        return payload
    park = problem.park
    now, origin, rest = problem.now, problem.origin, problem.first_rest
    for order, project in enumerate(route, start=1):
        walk = int(park.walk[origin, project])
        departure = now + rest
        arrival = departure + walk
        wait = int(problem.wait[origin][project][departure - OPEN_TIME])
        finish = int(problem.step(origin, project, now, rest))
        payload["stops"].append({
            "stopOrder": order, "attractionId": park.ids[project],
            "arrivalTime": clock_text(arrival), "startTime": clock_text(arrival + wait),
            "departureTime": clock_text(finish), "walkMinutes": walk, "waitMinutes": wait,
            "rideMinutes": finish - arrival - wait, "restMinutes": rest,
        })
        now, origin, rest = finish, project, problem.rest
    payload["attractionIds"] = [stop["attractionId"] for stop in payload["stops"]]
    payload["totalMinutes"] = now - problem.now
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

    @app.post("/api/v1/route-recommendations")
    def recommend():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error("INVALID_INPUT", "Expected a JSON object.", 400)
        day = data.get("dayType")
        algorithm = data.get("algorithm", "sa")
        closure = data.get("simulateClosure", False)
        start, end = data.get("startTime"), data.get("endTime")
        must = data.get("mustPlayIds")
        if (not isinstance(day, str) or day not in DAY_GROUPS
                or not isinstance(algorithm, str) or algorithm not in SEARCHES
                or type(closure) is not bool):
            return error("INVALID_INPUT", "Invalid day type, algorithm or closure setting.", 400)
        if not all(isinstance(t, str) and re.fullmatch(r"[0-9]{2}:[0-9]{2}", t)
                   for t in (start, end)):
            return error("INVALID_TIME", "Use HH:MM for both visit times.", 400)
        try:
            start, end = minutes(start), minutes(end)
        except ValueError:
            return error("INVALID_TIME", "Enter valid visit times.", 400)
        if not valid_visit(start, end):
            return error("INVALID_TIME", "Visit time must be within 10:00–20:00.", 400)

        _, park, closure_ids = park_data()
        indices = {project: i for i, project in enumerate(park.ids)}
        if (not isinstance(must, list) or not must
                or not all(isinstance(project, str) and project in indices for project in must)):
            return error("INVALID_MUST_PLAY", "Select at least one valid must-play project.", 400)
        selected = {indices[i] for i in must}
        closed_ids = closure_ids if closure else frozenset()
        closed = {indices[i] for i in closed_ids}
        blocked = selected & closed
        warnings = [{"code": "MUST_PLAY_CLOSED", "attractionId": park.ids[i]}
                    for i in sorted(blocked)]
        if blocked:
            routes = [{"mode": mode, "status": "NO_FEASIBLE_ROUTE", "attractionIds": [],
                       "totalMinutes": None, "stops": []} for mode in MODES]
        else:
            try:
                base, bank, scale, rho = forecast_data()
                profile = base[list(DAY_GROUPS[day])].mean(axis=0)
                simulation = SimulationClock(random_day(profile, bank, scale, DEMO_SEED))
                curve = simulation.predict(profile, rho, start)
                tables = park.tables(curve)
                options = {} if algorithm == "sa" else {"model": risk_tables()[algorithm]}
            except (OSError, ValueError, ImportError, pickle.PickleError, EOFError):
                app.logger.exception("USS model data could not be loaded")
                return error("MODEL_UNAVAILABLE", "The selected model could not be loaded.", 503)
            routes = []
            for mode in MODES:
                candidates = select_candidates(mode, selected, closed, [], curve, start)
                problem = Problem(park, tables, start, end, park.entrance,
                                  selected, candidates, mode)
                route = SEARCHES[algorithm](problem, DEMO_SEED, **options)
                status = "OK" if route else exact_status(problem)
                routes.append(format_route(problem, route, status))
        return jsonify(startNodeId=ENTRANCE, dayType=day, algorithm=algorithm,
                       simulateClosure=closure, closedAttractionIds=sorted(closed_ids),
                       waitTimeSource="historical_profile_and_simulated_observations",
                       routes=routes, warnings=warnings)

    return app


if __name__ == "__main__":
    create_app().run()
