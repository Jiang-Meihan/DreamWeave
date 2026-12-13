"""2 号验收脚本：针对 USS_Route_Planner_Complete（7 个算法的版本）。

检查项：
  1. 两种模式都必须覆盖全部必玩项目
  2. 最后一站不晚于离园时间；游乐设施 19:30 前到达
  3. 开启模拟停运时，不安排停运项目
  4. 步行 + 等待 + 游玩 + 休息 = 总耗时，且逐站时间自洽
  5. 「搜索没找到」与「已确认无解」是否区分

用法：
    python verify_complete.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import numpy as np                                       # noqa: E402

from algorithms import (a_star, dfs_pruning, genetic_algorithm,   # noqa: E402
                        greedy, simulated_annealing)
from calculate_wait_times import SimulationClock, random_day       # noqa: E402
from rules.data_loader import load_park_map                        # noqa: E402
from rules.route_cost import Park, Problem                         # noqa: E402
from rules.route_rules import (MODES, OPEN_TIME, QUEUE_CUTOFF,     # noqa: E402
                               select_candidates)

OUTPUT = ROOT / "output"

ALGORITHMS = [
    ("greedy", lambda p, seed: greedy.greedy(p)),
    ("dfs", lambda p, seed: dfs_pruning.search(p)),
    ("a_star", lambda p, seed: a_star.search(p)),
    ("genetic", lambda p, seed: genetic_algorithm.ga(p, seed)),
    ("annealing", lambda p, seed: simulated_annealing.sa(p, seed)),
]

# (日类型, 入园, 离园, 必玩, 是否开启模拟停运)
CASES = [
    ("weekday", "10:00", "12:00", ["revenge_of_the_mummy"], False),
    ("weekday", "10:00", "16:00", ["revenge_of_the_mummy", "transformers"], False),
    ("weekend", "10:00", "16:00", ["transformers"], False),
    ("public_holiday", "10:00", "14:00", ["magic_potion_spin", "accelerator"], False),
    ("weekday", "10:00", "16:00", ["revenge_of_the_mummy"], True),
    ("weekday", "10:00", "10:12", ["revenge_of_the_mummy"], False),
]

failures = []


def check(case, algo, mode, name, ok, detail=""):
    if not ok:
        failures.append(f"{case}/{algo}/{mode}: {name} {detail}")


def parse_clock(text):
    return int(text[:2]) * 60 + int(text[3:])


def closed_ids():
    with (OUTPUT / "ride_closure.json").open(encoding="utf-8") as stream:
        scenario = json.load(stream)
    return {item["attractionId"] for item in scenario["attractions"]
            if item["status"] == "CLOSED"}


def load_context(day, start):
    park = Park(load_park_map())
    with np.load(OUTPUT / "forecast_model.npz", allow_pickle=False) as model:
        base, bank = model["base"], model["bank"]
        scale, rho = float(model["scale"]), float(model["rho"])
    group = {"weekday": [0, 1, 2, 3, 4], "weekend": [5, 6], "public_holiday": [7]}[day]
    profile = base[group].mean(axis=0)
    simulation = SimulationClock(random_day(profile, bank, scale, 2026))
    curve = simulation.predict(profile, rho, start)
    return park, park.tables(curve), curve


def stops_of(park, problem, route):
    now, origin, rest = problem.now, problem.origin, problem.first_rest
    stops = []
    for project in route:
        walk = int(park.walk[origin, project])
        departure = now + rest
        arrival = departure + walk
        index = departure - OPEN_TIME
        wait = int(problem.wait[origin][project][index])
        finish = int(problem.step(origin, project, now, rest))
        stops.append({"id": park.ids[project], "rest": rest, "departure": departure,
                      "arrival": arrival, "wait": wait, "finish": finish,
                      "ride": finish - arrival - wait, "project": project})
        now, origin, rest = finish, project, problem.rest
    return stops, now - problem.now


def normalize(result):
    """dfs / a_star 返回 (route, incomplete)；其余算法直接返回 route。"""
    if isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], bool):
        return result[0], result[1]
    return result, None


def main():
    closed_names = closed_ids()
    print(f"算法: {', '.join(name for name, _ in ALGORITHMS)}")
    print(f"模拟停运清单: {sorted(closed_names)}\n")
    print(f"{'用例':<44}{'算法':<11}{'模式':<9}{'行程':>4}{'总':>6}  状态")
    print("-" * 104)

    for day, start_text, end_text, must, closure in CASES:
        start, end = parse_clock(start_text), parse_clock(end_text)
        park, tables, curve = load_context(day, start)
        index_of = {name: i for i, name in enumerate(park.ids)}
        required = {index_of[m] for m in must}
        closed = {index_of[i] for i in closed_names} if closure else set()

        for mode in MODES:
            candidates = select_candidates(mode, required, closed, [], curve, start)
            for algo, run in ALGORITHMS:
                title = f"{day} {start_text}-{end_text} {','.join(must)}{' +closure' if closure else ''}"
                problem = Problem(park, tables, start, end, park.entrance,
                                  required, candidates, mode)
                route, incomplete = normalize(run(problem, 2026))

                if route is None:
                    status = "SEARCH_FAILED" if incomplete else "NO_FEASIBLE_ROUTE"
                    print(f"{title:<44}{algo:<11}{mode:<9}{0:>4}{0:>6}  {status}")
                    if title.endswith("10:12 revenge_of_the_mummy") and incomplete:
                        check(title, algo, mode, "已穷尽却报搜索失败", False, status)
                    continue

                stops, total = stops_of(park, problem, route)
                ids = [s["id"] for s in stops]
                print(f"{title:<44}{algo:<11}{mode:<9}{len(ids):>4}{total:>6}  OK")

                missing = {park.ids[i] for i in required} - set(ids)
                check(title, algo, mode, "必玩未覆盖", not missing, str(missing))
                check(title, algo, mode, "超过离园时间", stops[-1]["finish"] <= end)
                if closure:
                    check(title, algo, mode, "安排了停运项目", not (set(ids) & closed_names))
                rebuilt = sum(s["rest"] + (s["arrival"] - s["departure"]) + s["wait"] + s["ride"]
                              for s in stops)
                check(title, algo, mode, "四项之和不等于总耗时", rebuilt == total,
                      f"{rebuilt} vs {total}")
                previous = None
                for stop in stops:
                    if previous is None:
                        check(title, algo, mode, "首站有缓冲", stop["rest"] == 0)
                        check(title, algo, mode, "首站出发时间不等于入园", stop["departure"] == start)
                    else:
                        check(title, algo, mode, "站间缓冲不正确",
                              stop["departure"] == previous + stop["rest"])
                    previous = stop["finish"]
                for stop in stops:
                    if stop["project"] < 14:
                        check(title, algo, mode, "游乐设施 19:30 后到达",
                              stop["arrival"] < QUEUE_CUTOFF)
        print()

    print("-" * 104)
    if failures:
        print(f"发现 {len(failures)} 处问题：")
        for item in failures[:30]:
            print("  -", item)
        return 1
    print("全部检查通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
