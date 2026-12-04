"""命令行入口：跑一个测试用例或一条自定义请求。

用法：
    python run.py --case normal_day
    python run.py --case peak_day --beam 5
    python run.py --request "{\"startNodeId\":\"entrance_main\", ...}"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from parkroute.data import load_map, load_operations
from parkroute.graph import walking_matrix
from parkroute.service import ApiError, solve

DATA_DIR = Path(__file__).resolve().parent / "data"
MAP_FILE = DATA_DIR / "park_map.json"

SCENARIOS = {
    "normal_day": "normal_day.json",
    "peak_day": "peak_day.json",
    "ride_closure": "ride_closure.json",
}


def load_case(case_id: str) -> dict:
    cases = json.loads((DATA_DIR / "test_cases.json").read_text(encoding="utf-8"))
    for case in cases:
        if case["caseId"] == case_id:
            return case
    raise SystemExit(f"unknown case: {case_id}")


def run(request: dict, scenario: str, beam: int, pruning: bool = True,
        stats: bool = False) -> dict:
    map_data = load_map(MAP_FILE)
    ops = load_operations(DATA_DIR / SCENARIOS[scenario])
    matrix = walking_matrix(map_data)
    return solve(request, map_data, ops, matrix, beam_width=beam,
                 pruning=pruning, with_stats=stats)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):      # Windows 控制台默认 GBK，中文会乱码
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="园区路线推荐 - 搜索模块")
    parser.add_argument("--case", help="test_cases.json 里的 caseId")
    parser.add_argument("--scenario", default="normal_day", choices=list(SCENARIOS))
    parser.add_argument("--beam", type=int, default=200, help="束宽，越小越快但可能漏掉最优解")
    parser.add_argument("--request", help="直接给一段 JSON 请求")
    parser.add_argument("--request-file", help="从文件读一段 JSON 请求（Windows 命令行引号麻烦时用这个）")
    parser.add_argument("--check", action="store_true", help="和测试用例的预期最短用时对比")
    parser.add_argument("--no-pruning", dest="pruning", action="store_false",
                        help="关闭提前剪枝（用于和开启时做搜索量对比）")
    parser.add_argument("--stats", action="store_true", help="打印扩展/剪枝状态数")
    args = parser.parse_args()

    if args.request_file:
        request = json.loads(Path(args.request_file).read_text(encoding="utf-8-sig"))
        case = None
    elif args.request:
        request = json.loads(args.request)
        case = None
    else:
        case = load_case(args.case or "normal_day")
        request = case["request"]
        if not args.request:
            args.scenario = case.get("scenarioId", args.scenario)

    if "entryTime" not in request:      # 测试用例里没有 entryTime，用计算起始时刻补上
        request = {**request, "entryTime": case["calculationStartAt"] if case else "2026-12-05T10:00:00+08:00"}

    try:
        response = run(request, args.scenario, args.beam, args.pruning, args.stats)
    except ApiError as error:
        print(json.dumps({"status": error.status, "code": error.code,
                          "field": error.field, "message": error.message},
                         ensure_ascii=False, indent=2))
        return 1

    stats = response.pop("_stats", None)
    print(json.dumps(response, ensure_ascii=False, indent=2))
    if stats:
        print(f"[stats] 剪枝={'开' if args.pruning else '关'} 束宽={args.beam} "
              f"扩展状态={stats['expanded']} 剪掉={stats['pruned']}", file=sys.stderr)

    if args.check and case:
        expected = case.get("expectedShortestTime") or {}
        shortest = next((r for r in response["routes"]
                         if r["strategy"] == "SHORTEST_TIME"), None)
        got = shortest["totalMinutes"] if shortest else None
        want = expected.get("totalMinutes")
        ok = got == want
        print(f"\n[check] SHORTEST_TIME 期望 {want} 分钟，实际 {got} 分钟 -> {'通过' if ok else '不一致'}",
              file=sys.stderr)
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
