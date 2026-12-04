"""路网最短路：Dijkstra 单源 + 全源步行时间矩阵。

为什么先做全源：园区只有 17 个节点，一次性把所有点对的最短步行时间算好，
之后搜索时每扩展一站就是一次查表，不用反复跑 Dijkstra。
"""
from __future__ import annotations

import heapq
import math

from .data import MapData


def dijkstra(adjacency: dict[str, list[tuple[str, int]]], source: str) -> dict[str, int]:
    """从 source 出发到各点的最短步行分钟数；不可达的点不出现。"""
    dist: dict[str, int] = {source: 0}
    heap: list[tuple[int, str]] = [(0, source)]
    while heap:
        d, node = heapq.heappop(heap)
        if d > dist.get(node, math.inf):
            continue
        for nxt, weight in adjacency[node]:
            nd = d + weight
            if nd < dist.get(nxt, math.inf):
                dist[nxt] = nd
                heapq.heappush(heap, (nd, nxt))
    return dist


def walking_matrix(map_data: MapData) -> dict[str, dict[str, int]]:
    """所有节点两两之间的最短步行分钟数，matrix[a][b]。"""
    matrix: dict[str, dict[str, int]] = {}
    for node_id in map_data.nodes:
        matrix[node_id] = dijkstra(map_data.adjacency, node_id)
    return matrix
