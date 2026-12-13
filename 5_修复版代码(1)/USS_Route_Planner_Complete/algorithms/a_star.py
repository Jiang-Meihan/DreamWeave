"""A* best-first search using an optimistic bound and priority queue.
The 1200-state limit and tie-breaking order are unchanged.
"""
import math
import heapq
import itertools
from algorithms.greedy import greedy

def bound(p, route, t):
    remaining = p.req - set(route)
    costs = [p.minservice[i] for i in remaining]
    if t + sum(costs) > p.end:
        return None
    if p.mode == 'relaxed':
        return (t + sum(costs), -len(p.candidates))
    budget = p.end - t
    upper = len(route)
    for cost in sorted((p.minservice[i] for i in p.candidates if i not in route)):
        if cost > budget:
            break
        budget -= cost
        upper += 1
    return (-upper, t)

def search(p, limit=1200):
    best = greedy(p)
    bestkey = p.key(best, p.evaluate(best)) if best is not None else (math.inf, math.inf)
    queue = []
    serial = itertools.count()
    root = ((), p.now, p.origin, p.first_rest)
    heapq.heappush(queue, ((-math.inf, -math.inf), next(serial), root))
    expanded = 0
    while queue and expanded < limit:
        _, _, state = heapq.heappop(queue)
        route, t, origin, rest = state
        expanded += 1
        b = bound(p, route, t)
        if b is None or b >= bestkey:
            continue
        if p.req.issubset(route):
            key = p.key(route, t)
            if key < bestkey:
                best, bestkey = route, key
            if p.mode == 'relaxed':
                continue
        children = []
        for i in p.candidates:
            if i in route:
                continue
            nt = p.step(origin, i, t, rest)
            if nt <= p.end:
                child = (route + (i,), nt, i, p.rest)
                cb = bound(p, child[0], nt)
                if cb is not None and cb < bestkey:
                    children.append((i not in p.req, nt, child, cb))
        for _, __, child, cb in children:
            heapq.heappush(queue, (cb, next(serial), child))
    return best, bool(queue)
