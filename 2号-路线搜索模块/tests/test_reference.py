"""对照 4 号交付包 test_cases.json 的验收测试。

运行：
    python tests/test_reference.py

不需要 pytest，直接 python 跑，最后打印 PASS/FAIL。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from parkroute.data import load_map, load_operations          # noqa: E402
from parkroute.graph import walking_matrix                    # noqa: E402
from parkroute.service import solve                           # noqa: E402

DATA = ROOT / "data"
SCENARIOS = {
    "normal_day": "normal_day.json",
    "peak_day": "peak_day.json",
    "ride_closure": "ride_closure.json",
}

MAP = load_map(DATA / "park_map.json")
MATRIX = walking_matrix(MAP)
CASES = json.loads((DATA / "test_cases.json").read_text(encoding="utf-8"))

failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        print(f"  PASS  {name}")
    else:
        print(f"  FAIL  {name}  {detail}")
        failures.append(name)


def solve_case(case: dict) -> dict:
    ops = load_operations(DATA / SCENARIOS[case["scenarioId"]])
    request = dict(case["request"])
    request.setdefault("entryTime", case["calculationStartAt"])
    return solve(request, MAP, ops, MATRIX)


print("1. 路网自检")
check("17 个节点", len(MAP.nodes) == 17, str(len(MAP.nodes)))
check("27 条边", len(MAP.edges) == 27, str(len(MAP.edges)))
check("全连通（任意两点可达）",
      all(len(MATRIX[a]) == len(MAP.nodes) for a in MAP.nodes))
check("步行时间对称",
      all(MATRIX[a][b] == MATRIX[b][a] for a in MAP.nodes for b in MAP.nodes))

print("2. 四个测试用例")
for case in CASES:
    case_id = case["caseId"]
    response = solve_case(case)
    routes = response["routes"]
    shortest = next((r for r in routes if r["strategy"] == "SHORTEST_TIME"), None)
    expected = case.get("expectedShortestTime") or {}

    if case_id == "ride_closure":
        # 4 号有两种版本的用例：
        #   没有 mustPlayIds（旧版）-> 勾选项必须全覆盖，停运即整个请求无解
        #   有 mustPlayIds（A 方案）-> 必玩照排，停运的勾选项跳过并告警，34 分钟
        has_must = bool(dict(case["request"]).get("mustPlayIds"))
        if has_must:
            check("ride_closure（A 方案）：跳过停运的勾选项，34 分钟",
                  shortest is not None and shortest["totalMinutes"] == 34
                  and shortest["attractionIds"] == ["space_ride"],
                  str(shortest and shortest["attractionIds"]))
            check("ride_closure（A 方案）：返回 ATTRACTION_CLOSED",
                  {"code": "ATTRACTION_CLOSED", "attractionId": "roller_coaster"} in response["warnings"],
                  str(response["warnings"]))
        else:
            check("ride_closure（旧版）：新规则下无解",
                  routes == [], str(routes))
            check("ride_closure（旧版）：ATTRACTION_CLOSED + NO_FEASIBLE_ROUTE",
                  response["warnings"] == [{"code": "ATTRACTION_CLOSED", "attractionId": "roller_coaster"},
                                           {"code": "NO_FEASIBLE_ROUTE"}],
                  str(response["warnings"]))
        continue

    if expected:
        check(f"{case_id}: 最短用时 {expected['totalMinutes']}",
              shortest is not None and shortest["totalMinutes"] == expected["totalMinutes"],
              f"实际 {shortest['totalMinutes'] if shortest else None}")
        if shortest and expected.get("acceptedAttractionOrders"):
            check(f"{case_id}: 游玩顺序",
                  shortest["attractionIds"] in expected["acceptedAttractionOrders"],
                  str(shortest["attractionIds"]))
    if case.get("expectedWarnings") is not None:
        check(f"{case_id}: 警告",
              response["warnings"] == case["expectedWarnings"],
              str(response["warnings"]))
    if case.get("expectedResponse"):
        check(f"{case_id}: 无解",
              routes == [] and response["warnings"] == case["expectedResponse"]["warnings"],
              str(response["warnings"]))

# 设了必玩时，停运的普通勾选项可以跳过（API v0.4 第 3 条）
ops_closure = load_operations(DATA / SCENARIOS["ride_closure"])
partial = solve({
    "startNodeId": "entrance_main",
    "entryTime": "2026-12-05T10:00:00+08:00",
    "preferredIpIds": [],
    "selectedAttractionIds": ["roller_coaster"],
    "mustPlayIds": ["space_ride"],
    "timeBudgetMinutes": 120,
}, MAP, ops_closure, MATRIX)
partial_shortest = next((r for r in partial["routes"] if r["strategy"] == "SHORTEST_TIME"), None)
check("有必玩时，停运的普通勾选项可跳过并告警",
      partial_shortest is not None
      and partial_shortest["attractionIds"] == ["space_ride"]
      and {"code": "ATTRACTION_CLOSED", "attractionId": "roller_coaster"} in partial["warnings"],
      str(partial["warnings"]))

print("3. 输出结构")
response = solve_case(CASES[0])
first = response["routes"][0]
check("包含 stops 逐站明细", isinstance(first.get("stops"), list) and first["stops"])
check("stopOrder 从 1 递增",
      [s["stopOrder"] for s in first["stops"]] == list(range(1, len(first["stops"]) + 1)))
check("到达时刻递增",
      all(first["stops"][i]["arrivalTime"] < first["stops"][i + 1]["arrivalTime"]
          for i in range(len(first["stops"]) - 1)))
check("totalMinutes = 最后一站离开 - 入园",
      (datetime.fromisoformat(first["stops"][-1]["departureTime"])
       - datetime.fromisoformat(dict(CASES[0]["request"]).get("entryTime", CASES[0]["calculationStartAt"]))
       ).total_seconds() / 60 == first["totalMinutes"])
check("totalMinutes = 步行 + 排队 + 游玩 之和",
      sum(s["walkMinutes"] + s["waitMinutes"] + s["rideMinutes"] for s in first["stops"])
      == first["totalMinutes"])

print("4. 8 号验收用例（TC-01 ~ TC-04）")


def solve_scenario(scenario: str, request: dict) -> dict:
    ops = load_operations(DATA / SCENARIOS[scenario])
    return solve(dict(request), MAP, ops, MATRIX)


def shortest_of(response: dict):
    return next((r for r in response["routes"] if r["strategy"] == "SHORTEST_TIME"), None)


BASE_REQUEST = {
    "startNodeId": "entrance_main",
    "entryTime": "2026-12-05T10:00:00+08:00",
    "preferredIpIds": ["space"],
    "selectedAttractionIds": ["roller_coaster", "space_ride"],
    "mustPlayIds": [],
    "timeBudgetMinutes": 120,
}

normal = solve_scenario("normal_day", BASE_REQUEST)
peak = solve_scenario("peak_day", BASE_REQUEST)

check("TC-01 正常推荐返回三条路线", len(normal["routes"]) == 3, str(len(normal["routes"])))
check("TC-01 正常推荐路线含逐站明细", bool(shortest_of(normal)["stops"]))

check("TC-04 切换高峰日后结果重算",
      shortest_of(peak)["totalMinutes"] != shortest_of(normal)["totalMinutes"],
      f"{shortest_of(peak)['totalMinutes']} vs {shortest_of(normal)['totalMinutes']}")
check("TC-04 高峰日排队分钟数高于普通日",
      sum(s["waitMinutes"] for s in shortest_of(peak)["stops"])
      > sum(s["waitMinutes"] for s in shortest_of(normal)["stops"]))

tight = solve_scenario("normal_day", {
    **BASE_REQUEST, "mustPlayIds": ["phantom_opera"],
    "selectedAttractionIds": [], "preferredIpIds": [], "timeBudgetMinutes": 5,
})
check("TC-02 预算不足返回无解",
      tight["routes"] == [] and {"code": "NO_FEASIBLE_ROUTE"} in tight["warnings"],
      str(tight["warnings"]))

closed = solve_scenario("ride_closure", {
    **BASE_REQUEST, "mustPlayIds": ["roller_coaster"],
    "selectedAttractionIds": [], "preferredIpIds": [],
})
check("TC-03 必玩停运不擅自跳过",
      closed["routes"] == []
      and {"code": "MUST_PLAY_CLOSED", "attractionId": "roller_coaster"} in closed["warnings"],
      str(closed["warnings"]))

print()
if failures:
    print(f"FAILED: {len(failures)} 项未通过")
    raise SystemExit(1)
print("ALL PASSED")
