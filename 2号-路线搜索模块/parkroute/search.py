"""核心搜索：束搜索（beam search）+ 时间推进。

状态 =（当前节点，已玩设施集合，当前时刻，已走的路）
每扩展一站：

    到达时刻 = 当前时刻 + 最短步行分钟
    排队分钟 = 到达时刻所在时段的排队数据
    离开时刻 = 到达时刻 + 排队分钟 + 游玩时长
    超过时间预算、或超过闭园时间 -> 丢掉这个分支

束搜索：每一轮把「当前所有半成品路线」各扩展下一站，按策略打分，
只保留最好的 beam_width 条继续往下长。beam_width 足够大时等价于穷举。
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from .data import MapData, OpsData

SHORTEST_TIME = "SHORTEST_TIME"
LOWEST_CROWD = "LOWEST_CROWD"
MOST_ATTRACTIONS = "MOST_ATTRACTIONS"


@dataclass(frozen=True)
class Stop:
    attraction_id: str
    walk: int
    arrival: int
    wait: int
    ride: int
    departure: int


@dataclass(frozen=True)
class State:
    node_id: str
    clock: int
    visited: frozenset[str]
    stops: tuple[Stop, ...]
    walked: int
    waited: int
    crowd: int


@dataclass
class Route:
    strategy: str
    stops: list[Stop]
    entry: int
    total: int
    walked: int
    waited: int
    crowd: int

    @property
    def attraction_ids(self) -> list[str]:
        return [s.attraction_id for s in self.stops]


class SearchContext:
    def __init__(self, map_data: MapData, ops: OpsData,
                 matrix: dict[str, dict[str, int]], start_node: str,
                 entry: int, budget: int, beam_width: int = 200,
                 pruning: bool = True, required: set[str] | None = None):
        self.map = map_data
        self.ops = ops
        self.matrix = matrix
        self.start_node = start_node
        self.entry = entry
        self.budget = budget
        self.beam_width = beam_width
        self.pruning = pruning
        self.required = set(required or ())
        self.stats = {"expanded": 0, "pruned": 0}


def _lower_bound(state: State, ctx: SearchContext) -> int:
    """剩余必玩设施所需时间的下界（可采纳：不会高估，因此剪枝不会剪掉最优解）。
    下界 = 从当前节点到最近剩余设施的最短步行 + 每个剩余设施的游玩时长与最小排队之和。
    """
    remaining = ctx.required - state.visited
    if not remaining:
        return 0
    nearest = min(ctx.matrix[state.node_id].get(a, 10 ** 9) for a in remaining)
    fixed = sum(ctx.map.nodes[a].ride_minutes + ctx.ops.min_wait(a) for a in remaining)
    return nearest + fixed


def advance(state: State, attraction_id: str, ctx: SearchContext) -> State | None:
    """从当前状态走到 attraction_id 玩一站；不可行返回 None。"""
    if ctx.pruning and state.clock + _lower_bound(state, ctx) > ctx.entry + ctx.budget:
        ctx.stats["pruned"] += 1
        return None

    node = ctx.map.nodes[attraction_id]
    walk = ctx.matrix[state.node_id].get(attraction_id)
    if walk is None:                      # 路网不通
        return None

    arrival = state.clock + walk
    op = ctx.ops.at(attraction_id, arrival)
    if op is None or op.status != "OPEN":  # 到达时停运 / 无数据
        return None

    departure = arrival + op.wait + node.ride_minutes
    if departure > ctx.ops.close_min:      # 闭园前必须结束
        return None
    if departure - ctx.entry > ctx.budget:  # 必须落在时间预算内
        return None

    stop = Stop(attraction_id, walk, arrival, op.wait, node.ride_minutes, departure)
    return State(
        node_id=attraction_id,
        clock=departure,
        visited=state.visited | {attraction_id},
        stops=state.stops + (stop,),
        walked=state.walked + walk,
        waited=state.waited + op.wait,
        crowd=state.crowd + op.crowd,
    )


def _partial_key(state: State, strategy: str):
    """半成品路线的排序键：越小越好。"""
    if strategy == LOWEST_CROWD:
        return (state.crowd, state.clock)
    if strategy == MOST_ATTRACTIONS:
        return (-len(state.visited), state.clock)
    return (state.clock,)


def _final_key(route: Route, strategy: str):
    """同分规则（3 号 7.0）：
    SHORTEST_TIME    总用时 -> 拥挤度总和 -> 设施数（多者优先）
    LOWEST_CROWD     拥挤度总和 -> 总用时 -> 设施数（多者优先）
    MOST_ATTRACTIONS 设施数（多者优先）-> 总用时 -> 拥挤度总和
    """
    if strategy == LOWEST_CROWD:
        return (route.crowd, route.total, -len(route.stops))
    if strategy == MOST_ATTRACTIONS:
        return (-len(route.stops), route.total, route.crowd)
    return (route.total, route.crowd, -len(route.stops))


def _to_route(state: State, ctx: SearchContext, strategy: str) -> Route:
    return Route(
        strategy=strategy,
        stops=list(state.stops),
        entry=ctx.entry,
        total=state.clock - ctx.entry,
        walked=state.walked,
        waited=state.waited,
        crowd=state.crowd,
    )


def beam_search(ctx: SearchContext, candidates: list[str],
                required: set[str], strategy: str) -> Route | None:
    """在 candidates 里搜索满足 required 的一条路线。"""
    start = State(ctx.start_node, ctx.entry, frozenset(), (), 0, 0, 0)
    beam = [start]
    best: Route | None = None

    for _ in range(len(candidates)):
        next_beam: list[State] = []
        for state in beam:
            for attraction_id in candidates:
                if attraction_id in state.visited:
                    continue
                nxt = advance(state, attraction_id, ctx)
                if nxt is not None:
                    ctx.stats["expanded"] += 1
                    next_beam.append(nxt)
        if not next_beam:
            break

        next_beam.sort(key=lambda s: _partial_key(s, strategy))
        beam = next_beam[: ctx.beam_width]

        for state in beam:
            if not required.issubset(state.visited):
                continue
            route = _to_route(state, ctx, strategy)
            if best is None or _final_key(route, strategy) < _final_key(best, strategy):
                best = route

    return best


def best_single_stop(ctx: SearchContext, candidates: list[str],
                     strategy: str) -> Route | None:
    """没有必玩、也没有勾选设施，只有 IP 偏好时：挑一站最合适的。"""
    best: Route | None = None
    for attraction_id in candidates:
        state = advance(State(ctx.start_node, ctx.entry, frozenset(), (), 0, 0, 0),
                        attraction_id, ctx)
        if state is None:
            continue
        route = _to_route(state, ctx, strategy)
        if best is None or _final_key(route, strategy) < _final_key(best, strategy):
            best = route
    return best
