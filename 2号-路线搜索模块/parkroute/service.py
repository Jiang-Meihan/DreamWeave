"""把一次 API 请求变成响应：参数校验 -> 选候选设施 -> 三种策略各搜一次 -> 组装 JSON。"""
from __future__ import annotations

from datetime import datetime, timedelta

from .data import MapData, OpsData, TZ
from .graph import walking_matrix
from .search import (LOWEST_CROWD, MOST_ATTRACTIONS, SHORTEST_TIME, Route,
                     SearchContext, beam_search, best_single_stop)

STRATEGIES = (SHORTEST_TIME, LOWEST_CROWD, MOST_ATTRACTIONS)


class ApiError(Exception):
    def __init__(self, status: int, code: str, field: str | None = None,
                 message: str = ""):
        super().__init__(message or code)
        self.status = status
        self.code = code
        self.field = field
        self.message = message or code


def parse_entry_time(text: str) -> datetime:
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        raise ApiError(400, "INVALID_INPUT", "entryTime",
                       "Entry time must be ISO 8601.")
    if dt.tzinfo is None:
        raise ApiError(400, "INVALID_INPUT", "entryTime",
                       "Entry time must include a timezone offset.")
    return dt.astimezone(TZ)


def _clock_of(dt: datetime) -> int:
    return dt.hour * 60 + dt.minute


def _iso(day: datetime, clock: int) -> str:
    moment = day.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=clock)
    return moment.isoformat()


def validate(request: dict, map_data: MapData, ops: OpsData) -> None:
    if not isinstance(request, dict):
        raise ApiError(400, "INVALID_INPUT", None, "Request body must be an object.")

    start = request.get("startNodeId")
    if not start or start not in map_data.nodes:
        raise ApiError(400, "INVALID_INPUT", "startNodeId",
                       "startNodeId must be an existing map node.")

    entry_text = request.get("entryTime")
    if not entry_text:
        raise ApiError(400, "INVALID_INPUT", "entryTime", "entryTime is required.")
    entry = parse_entry_time(entry_text)
    clock = _clock_of(entry)
    if not (ops.open_min <= clock < ops.close_min):
        raise ApiError(400, "ENTRY_TIME_OUT_OF_RANGE", "entryTime",
                       "The requested visit is outside the supported time range.")

    budget = request.get("timeBudgetMinutes")
    if not isinstance(budget, int) or isinstance(budget, bool) or budget <= 0:
        raise ApiError(400, "INVALID_INPUT", "timeBudgetMinutes",
                       "Time budget must be a positive integer.")

    must = request.get("mustPlayIds") or []
    selected = request.get("selectedAttractionIds") or []
    ips = request.get("preferredIpIds") or []
    if not (must or selected or ips):
        raise ApiError(400, "INVALID_INPUT", None,
                       "At least one of mustPlayIds, selectedAttractionIds or preferredIpIds must be non-empty.")

    attraction_ids = set(map_data.attraction_ids)
    for field, ids in (("mustPlayIds", must), ("selectedAttractionIds", selected)):
        for attraction_id in ids:
            if attraction_id not in attraction_ids:
                raise ApiError(400, "INVALID_INPUT", field,
                               f"Unknown attraction id: {attraction_id}")

    known_ips = {n.ip_id for n in map_data.nodes.values() if n.ip_id}
    for ip in ips:
        if ip not in known_ips:
            raise ApiError(400, "INVALID_INPUT", "preferredIpIds",
                           f"Unknown IP id: {ip}")


def _candidates(request: dict, map_data: MapData, must: list[str],
                selected: list[str], ips: list[str]) -> list[str]:
    """候选设施 = 必玩 ∪ 勾选 ∪ IP 匹配，去重且保序。"""
    ordered: list[str] = []
    for attraction_id in list(must) + list(selected):
        if attraction_id not in ordered:
            ordered.append(attraction_id)
    for ip in ips:
        for attraction_id in map_data.attractions_of_ip(ip):
            if attraction_id not in ordered:
                ordered.append(attraction_id)
    return ordered


def _route_json(route: Route, entry_dt: datetime) -> dict:
    return {
        "strategy": route.strategy,
        "attractionIds": route.attraction_ids,
        "totalMinutes": route.total,
        "stops": [
            {
                "stopOrder": index + 1,
                "attractionId": stop.attraction_id,
                "arrivalTime": _iso(entry_dt, stop.arrival),
                "walkMinutes": stop.walk,
                "waitMinutes": stop.wait,
                "rideMinutes": stop.ride,
                "departureTime": _iso(entry_dt, stop.departure),
            }
            for index, stop in enumerate(route.stops)
        ],
    }


def solve(request: dict, map_data: MapData, ops: OpsData,
          matrix: dict[str, dict[str, int]] | None = None,
          beam_width: int = 200, pruning: bool = True,
          with_stats: bool = False) -> dict:
    validate(request, map_data, ops)

    entry_dt = parse_entry_time(request["entryTime"])
    entry = _clock_of(entry_dt)
    budget = request["timeBudgetMinutes"]
    must = list(dict.fromkeys(request.get("mustPlayIds") or []))
    selected = list(dict.fromkeys(request.get("selectedAttractionIds") or []))
    ips = list(request.get("preferredIpIds") or [])

    warnings: list[dict] = []
    selected = [a for a in selected if a not in must]   # 同时被勾选和必玩时，按必玩处理

    # 停运处理（API v0.4 / 3 号规则）
    #   必玩在游玩窗口内停运            -> MUST_PLAY_CLOSED + 无解
    #   有必玩，普通勾选项停运          -> 跳过并告警，其他照常
    #   没有必玩，任一勾选项停运        -> ATTRACTION_CLOSED + 无解（勾选的必须全覆盖）
    window_end = min(entry + budget, ops.close_min)
    closed_must = [a for a in must if not ops.open_in_window(a, entry, window_end)]
    if closed_must:
        warnings.extend({"code": "MUST_PLAY_CLOSED", "attractionId": a} for a in closed_must)
        warnings.append({"code": "NO_FEASIBLE_ROUTE"})
        return _response(ops, [], warnings, entry_dt)

    closed_selected = [a for a in selected if not ops.open_in_window(a, entry, window_end)]
    if closed_selected:
        warnings.extend({"code": "ATTRACTION_CLOSED", "attractionId": a}
                        for a in closed_selected)
        if not must:
            warnings.append({"code": "NO_FEASIBLE_ROUTE"})
            return _response(ops, [], warnings, entry_dt)
        selected = [a for a in selected if a not in closed_selected]

    if not (must or selected or ips):
        return _response(ops, [], [{"code": "NO_FEASIBLE_ROUTE"}], entry_dt)

    candidates = _candidates(request, map_data, must, selected, ips)
    required = set(must) if must else set(selected)
    ctx = SearchContext(map_data, ops, matrix or walking_matrix(map_data),
                        request["startNodeId"], entry, budget, beam_width,
                        pruning=pruning, required=required)

    routes: list[Route] = []
    for strategy in STRATEGIES:
        if strategy == MOST_ATTRACTIONS:
            route = beam_search(ctx, candidates, required, strategy)
        elif required:
            route = beam_search(ctx, list(required), required, strategy)
        else:
            route = best_single_stop(ctx, candidates, strategy)
        if route is not None:
            routes.append(route)

    if not routes:
        response = _response(ops, [], [{"code": "NO_FEASIBLE_ROUTE"}], entry_dt)
        if with_stats:
            response["_stats"] = dict(ctx.stats)
        return response

    response = _response(ops, routes, warnings, entry_dt)
    if with_stats:
        response["_stats"] = dict(ctx.stats)
    return response


def _response(ops: OpsData, routes: list[Route], warnings: list[dict],
              entry_dt: datetime) -> dict:
    return {
        "waitTimesUpdatedAt": ops.updated_at,
        "waitTimesSimulated": ops.simulated,
        "routes": [_route_json(route, entry_dt) for route in routes],
        "warnings": warnings,
    }
