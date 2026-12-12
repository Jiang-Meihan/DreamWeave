"""DFS + Pruning: optimistic bounds and a depth-first stack search.
The 1200-state limit is unchanged; capped results are not proofs of optimality.
"""
import math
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
    # Use the same greedy initial solution as the original experiment.
    best = greedy(p)
    bestkey = p.key(best, p.evaluate(best)) if best is not None else (math.inf, math.inf)
    stack = [((), p.now, p.origin, p.first_rest)]
    expanded = 0
    while stack and expanded < limit:
        route, t, origin, rest = stack.pop()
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
        # Reverse insertion: required and earlier finishing children pop first.
        children.sort(key=lambda x: (x[0], x[1]), reverse=True)
        for _, __, child, cb in children:
            stack.append(child)
    return best, bool(stack)
