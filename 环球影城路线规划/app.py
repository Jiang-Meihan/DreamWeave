"""Single web entry point for the Universal Studios Singapore planner."""
import re
from functools import lru_cache

from flask import Flask, jsonify, request

from algorithms.beam_search import search
from rules.data_loader import DAY_TYPES, load_data
from rules.route_rules import ENTRANCE, MODES, clock, make_request


@lru_cache(maxsize=6)
def planning_data(day_type, closure=False):
    return load_data(day_type, closure)


def format_route(mode, answer):
    route = answer["route"]
    result = {
        "mode": mode,
        "status": answer["status"],
        "attractionIds": [],
        "totalMinutes": None,
        "stops": [],
    }
    if route is None:
        return result
    result["attractionIds"] = list(route["route"])
    result["totalMinutes"] = route["total"]
    for order, step in enumerate(route["steps"], start=1):
        result["stops"].append({
            "stopOrder": order,
            "attractionId": step["id"],
            "arrivalTime": clock(step["arrival"]),
            "startTime": clock(step["start"]),
            "departureTime": clock(step["finish"]),
            "walkMinutes": step["walking"],
            "waitMinutes": step["waiting"],
            "rideMinutes": step["riding"],
            "restMinutes": step["rest"],
        })
    return result


def create_app():
    app = Flask(__name__, static_folder="web", static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 16384

    def error(code, message, status):
        return jsonify(error={"code": code, "message": message}), status

    @app.errorhandler(413)
    def too_large(_exc):
        return error("INVALID_INPUT", "请求内容过大。", 400)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/v1/map")
    def get_map():
        return jsonify(planning_data("weekday")["map"])

    @app.post("/api/v1/route-recommendations")
    def recommend():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error("INVALID_INPUT", "请提交 JSON 对象。", 400)
        day = payload.get("dayType")
        start, end = payload.get("startTime"), payload.get("endTime")
        must = payload.get("mustPlayIds")
        closure = payload.get("simulateClosure", False)
        if day not in DAY_TYPES or type(closure) is not bool:
            return error("INVALID_INPUT", "请选择有效的日期类型和运营情景。", 400)
        if not all(isinstance(t, str) and re.fullmatch(r"[0-9]{2}:[0-9]{2}", t)
                   for t in (start, end)):
            return error("INVALID_INPUT", "请输入 HH:MM 格式的入园和离园时间。", 400)
        if (not isinstance(must, list) or not must
                or not all(isinstance(i, str) and i for i in must)):
            return error("INVALID_INPUT", "请至少选择一个必玩项目。", 400)

        data = planning_data(day, closure)
        try:
            plans = [make_request(data, start, end, must, mode) for mode in MODES]
        except ValueError:
            return error("INVALID_INPUT", "请核对项目与时间。入园和离园须在 10:00–20:00 内，且入园早于离园。", 400)

        warnings = [{"code": "MUST_PLAY_CLOSED", "attractionId": i}
                    for i in sorted(plans[0]["closed_required"])]
        routes = [format_route(plan["mode"], search(plan, data)) for plan in plans]
        return jsonify(
            startNodeId=ENTRANCE,
            dayType=day,
            simulateClosure=closure,
            closedAttractionIds=sorted(data["closed"]),
            waitTimeSource="historical_day_type_average",
            routes=routes,
            warnings=warnings,
        )

    return app


if __name__ == "__main__":
    create_app().run()
