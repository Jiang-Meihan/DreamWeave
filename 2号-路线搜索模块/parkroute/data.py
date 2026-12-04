"""读取地图与运营数据，并按时刻查询运营状态。

数据来源：4 号成员交付包 v3.0
    park_map.json    17 个节点、27 条无向边、11 个设施
    normal_day.json / peak_day.json / ride_closure.json   分时段运营数据

约定（与 1 号 API v0.3、4 号 README 一致）：
    - 时间一律用「当天 0 点起的分钟数」表示，例如 10:00 -> 600
    - 时段左闭右开：[start, end)，正好 12:00 用下一时段的数据
    - 边权单位是分钟，双向
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=8))


def hm_to_min(text: str) -> int:
    hour, minute = text.split(":")
    return int(hour) * 60 + int(minute)


@dataclass(frozen=True)
class Node:
    node_id: str
    name_en: str
    node_type: str            # ATTRACTION / PUBLIC / JUNCTION
    ip_id: str | None
    ride_minutes: int
    x: float
    y: float
    zone_id: str | None = None

    @property
    def is_attraction(self) -> bool:
        return self.node_type == "ATTRACTION"


@dataclass(frozen=True)
class Edge:
    a: str
    b: str
    minutes: int


@dataclass(frozen=True)
class Operation:
    status: str               # OPEN / CLOSED
    wait: int
    crowd: int


@dataclass(frozen=True)
class Slot:
    start: int
    end: int
    operations: dict[str, Operation]


class MapData:
    def __init__(self, nodes: dict[str, Node], edges: list[Edge],
                 adjacency: dict[str, list[tuple[str, int]]]):
        self.nodes = nodes
        self.edges = edges
        self.adjacency = adjacency

    @property
    def attraction_ids(self) -> list[str]:
        return [n.node_id for n in self.nodes.values() if n.is_attraction]

    def attractions_of_ip(self, ip_id: str) -> list[str]:
        return [n.node_id for n in self.nodes.values()
                if n.is_attraction and n.ip_id == ip_id]


class OpsData:
    def __init__(self, scenario_id: str, simulated: bool, open_min: int,
                 close_min: int, updated_at: str, slots: list[Slot]):
        self.scenario_id = scenario_id
        self.simulated = simulated
        self.open_min = open_min
        self.close_min = close_min
        self.updated_at = updated_at
        self.slots = slots

    def slot_at(self, clock: int) -> Slot | None:
        """返回 clock 所在的时段；不在任何时段内返回 None。"""
        for slot in self.slots:
            if slot.start <= clock < slot.end:
                return slot
        return None

    def at(self, attraction_id: str, clock: int) -> Operation | None:
        slot = self.slot_at(clock)
        if slot is None:
            return None
        return slot.operations.get(attraction_id)

    def min_wait(self, attraction_id: str) -> int:
        """该设施在当天所有营业时段里的最小排队分钟，用于剪枝下界。"""
        best: int | None = None
        for slot in self.slots:
            op = slot.operations.get(attraction_id)
            if op is None or op.status != "OPEN":
                continue
            best = op.wait if best is None else min(best, op.wait)
        return best if best is not None else 0

    def open_in_window(self, attraction_id: str, start: int, end: int) -> bool:
        """在 [start, end) 这段时间内，是否存在可以游玩的时段。"""
        for slot in self.slots:
            if slot.end <= start or slot.start >= end:
                continue
            op = slot.operations.get(attraction_id)
            if op is not None and op.status == "OPEN":
                return True
        return False

    def closed_all_day(self, attraction_id: str) -> bool:
        """整个营业时段都不可玩（没有任何时段是 OPEN）。"""
        seen = False
        for slot in self.slots:
            op = slot.operations.get(attraction_id)
            if op is None:
                continue
            seen = True
            if op.status == "OPEN":
                return False
        return seen


def load_map(path: str | Path) -> MapData:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    nodes: dict[str, Node] = {}
    for item in raw["nodes"]:
        node = Node(
            node_id=item["nodeId"],
            name_en=item.get("nameEn", ""),
            node_type=item["nodeType"],
            ip_id=item.get("ipId"),
            ride_minutes=item.get("rideDurationMinutes", 0),
            x=item.get("x", 0.0),
            y=item.get("y", 0.0),
            zone_id=item.get("zoneId"),
        )
        nodes[node.node_id] = node

    edges: list[Edge] = []
    adjacency: dict[str, list[tuple[str, int]]] = {nid: [] for nid in nodes}
    for item in raw["edges"]:
        a, b, w = item["fromNodeId"], item["toNodeId"], item["walkingMinutes"]
        edges.append(Edge(a, b, w))
        adjacency[a].append((b, w))
        adjacency[b].append((a, w))   # 无向边，双向加入邻接表

    return MapData(nodes, edges, adjacency)


def load_operations(path: str | Path, updated_at: str | None = None) -> OpsData:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    slots: list[Slot] = []
    for item in raw["slots"]:
        ops = {
            a["attractionId"]: Operation(
                status=a["status"],
                wait=a.get("waitMinutes") or 0,
                crowd=a.get("crowdIndex") or 0,
            )
            for a in item["attractions"]
        }
        slots.append(Slot(hm_to_min(item["startTime"]),
                          hm_to_min(item["endTime"]), ops))

    slots.sort(key=lambda s: s.start)
    return OpsData(
        scenario_id=raw.get("scenarioId", ""),
        simulated=bool(raw.get("simulated", True)),
        open_min=hm_to_min(raw.get("openTime", "10:00")),
        close_min=hm_to_min(raw.get("closeTime", "20:00")),
        updated_at=updated_at or f"{raw.get('serviceDate', '')}T09:55:00+08:00",
        slots=slots,
    )
