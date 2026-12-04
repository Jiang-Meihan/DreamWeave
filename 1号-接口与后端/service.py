from datetime import timedelta

from park_data import Operations, attraction_nodes, timestamp
from planner import RouteCalculator, reference_search


class ApiError(Exception):
    def __init__(self, status, code, message, field=None):
        self.status = status
        self.body = {"error": {"code": code, "message": message}}
        if field:
            self.body["error"]["field"] = field


def invalid(field, message):
    return ApiError(400, "INVALID_INPUT", message, field)


def validate(payload, park_map, rides):
    if not isinstance(payload, dict):
        raise invalid("body", "Provide a JSON object.")
    start = payload.get("startNodeId")
    if not isinstance(start, str) or start not in {node["nodeId"] for node in park_map["nodes"]}:
        raise invalid("startNodeId", "Provide a valid map node ID.")
    budget = payload.get("timeBudgetMinutes")
    if type(budget) is not int or budget <= 0:
        raise invalid("timeBudgetMinutes", "Time budget must be a positive integer.")
    try:
        entry = timestamp(payload.get("entryTime"))
    except ValueError:
        raise invalid("entryTime", "Provide an ISO 8601 timestamp with a timezone.") from None

    ip_ids = {ride["ipId"] for ride in rides.values()}
    selections = {}
    for field, allowed in (("preferredIpIds", ip_ids), ("selectedAttractionIds", rides), ("mustPlayIds", rides)):
        values = payload.get(field)
        if not isinstance(values, list) or any(not isinstance(v, str) or v not in allowed for v in values):
            raise invalid(field, "Provide a list of valid IDs.")
        selections[field] = list(dict.fromkeys(values))
    if not any(selections.values()):
        raise invalid("selectedAttractionIds", "Select at least one IP or attraction.")
    return entry, {**selections, "startNodeId": start, "entryTime": entry.isoformat(), "timeBudgetMinutes": budget}


def recommend(payload, park_map, operations_path, team_planner=None):
    rides = attraction_nodes(park_map)
    entry, inputs = validate(payload, park_map, rides)
    try:
        ops = Operations(operations_path, set(rides))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        raise ApiError(503, "OPERATIONS_UNAVAILABLE", "Operations data is temporarily unavailable.") from exc

    allowed = (ops.closes - entry).total_seconds() / 60
    if entry < ops.opens or inputs["timeBudgetMinutes"] > allowed:
        raise ApiError(400, "ENTRY_TIME_OUT_OF_RANGE", "The requested visit is outside the supported time range.")
    end = entry + timedelta(minutes=inputs["timeBudgetMinutes"])
    explicit = set(inputs["mustPlayIds"])
    selected = set(inputs["selectedAttractionIds"])
    required = explicit or selected
    preferred = {ride_id for ride_id, ride in rides.items() if ride["ipId"] in inputs["preferredIpIds"]}
    warnings = []
    blocked = False
    for ride_id in sorted(explicit | selected):
        if ops.closed_entire_window(ride_id, entry, end):
            code = "MUST_PLAY_CLOSED" if ride_id in explicit else "ATTRACTION_CLOSED"
            warnings.append({"code": code, "attractionId": ride_id})
            blocked = blocked or ride_id in required

    route = None
    if not blocked:
        start = inputs["startNodeId"]
        calculator = RouteCalculator(park_map, ops, entry, end)
        if team_planner is None:
            route = reference_search(calculator, start, required, preferred)
        else:
            result = team_planner(park_map, ops.raw, {
                **inputs, "requiredAttractionIds": sorted(required),
                "matchingIpAttractionIds": sorted(preferred)
            })
            if result is not None:
                order = result.get("attractionIds") if isinstance(result, dict) else result
                if not isinstance(order, list) or not all(isinstance(v, str) for v in order):
                    raise ValueError("Planner must return a list of attraction IDs or None.")
                correct = (set(order) == required) if required else (len(order) == 1 and order[0] in preferred)
                if not order or len(set(order)) != len(order) or not correct:
                    raise ValueError("Planner route does not match the selected attractions.")
                route = calculator.calculate(start, order)
                if route is None:
                    raise ValueError("Planner returned an infeasible route.")

    if route is None:
        warnings.append({"code": "NO_FEASIBLE_ROUTE"})
    return {"waitTimesUpdatedAt": ops.updated, "waitTimesSimulated": ops.simulated,
            "routes": [route] if route is not None else [], "warnings": warnings}
