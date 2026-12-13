"""Greedy route construction and insertion."""

def greedy(p):
    route = ()
    t = p.now
    origin = p.origin
    rest = p.first_rest
    while not p.req.issubset(route):
        options = [(p.step(origin, i, t, rest), i) for i in sorted(p.req - set(route))]
        t, i = min(options)
        if t > p.end:
            return None
        route += (i,)
        origin = i
        rest = p.rest
    while True:
        best = (p.key(route, t), route, t)
        for i in p.candidates:
            if i in route:
                continue
            for j in range(len(route) + 1):
                candidate = route[:j] + (i,) + route[j:]
                finish = p.evaluate(candidate)
                if finish is not None and p.key(candidate, finish) < best[0]:
                    best = (p.key(candidate, finish), candidate, finish)
        if best[1] == route:
            return route
        _, route, t = best
