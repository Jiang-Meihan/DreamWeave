import importlib
import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from park_data import load_map
from service import ApiError, recommend

ROOT = Path(__file__).resolve().parent


def create_app(map_path=None, operations_path=None, team_planner=None):
    map_path = map_path or os.getenv("PARK_MAP_FILE", ROOT / "data" / "demo_mini_map.json")
    operations_path = operations_path or os.getenv("PARK_OPERATIONS_FILE", ROOT / "data" / "demo_mini_normal_day.json")
    module_name = os.getenv("PARK_PLANNER_MODULE")
    if team_planner is None and module_name:
        team_planner = importlib.import_module(module_name).recommend_shortest
    park_map = load_map(map_path)
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 16384

    @app.get("/")
    def index():
        if (ROOT / "frontend" / "index.html").is_file():
            return send_from_directory(ROOT / "frontend", "index.html")
        return jsonify(map="/api/v1/map", recommendations="/api/v1/route-recommendations",
                       plannerMode="team_module" if team_planner is not None else "reference_search")

    @app.get("/static/<path:filename>")
    def frontend_assets(filename):
        return send_from_directory(ROOT / "frontend", filename)

    @app.get("/api/v1/map")
    def map_data():
        return jsonify(park_map)

    @app.post("/api/v1/route-recommendations")
    def recommendations():
        payload = request.get_json(silent=True)
        try:
            result = recommend(payload, park_map, operations_path, team_planner)
        except ApiError as exc:
            return jsonify(exc.body), exc.status
        except Exception:
            app.logger.exception("Route planner failed")
            return jsonify(error={"code": "INTERNAL_ERROR", "message": "Route planning failed."}), 500
        response = jsonify(result)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify(error={"code": "INVALID_INPUT", "field": "body",
                              "message": "Request body exceeds 16 KB."}), 400

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
