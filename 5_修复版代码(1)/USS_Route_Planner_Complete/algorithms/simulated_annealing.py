"""SA and shared neighbourhood operations; risk is an optional energy penalty."""
import math, random
from algorithms.greedy import greedy

def initial(p, rng):
    r = greedy(p)
    if r is not None:
        return r
    required = sorted(p.req)
    for _ in range(40):
        rng.shuffle(required)
        r = tuple(required)
        if p.evaluate(r) is not None:
            return r
    return None

def neighbour(route, p, rng):
    r = list(route)
    unused = [i for i in p.candidates if i not in r]
    optional = [i for i in r if i not in p.req]
    action = rng.randrange(5)
    if action == 0 and len(r) > 1:
        a, b = rng.sample(range(len(r)), 2)
        r[a], r[b] = (r[b], r[a])
    elif action == 1 and len(r) > 1:
        a, b = rng.sample(range(len(r)), 2)
        r.insert(b, r.pop(a))
    elif action == 2 and unused:
        r.insert(rng.randrange(len(r) + 1), rng.choice(unused))
    elif action == 3 and optional:
        r.remove(rng.choice(optional))
    elif action == 4 and optional and unused:
        r[r.index(rng.choice(optional))] = rng.choice(unused)
    return tuple(r)

def sa(p, seed, iterations=240, risk=None, weight=0):
    rng = random.Random(seed)
    current = initial(p, rng)
    if current is None:
        return None
    cache = {}

    def energy(route, t):
        if route not in cache:
            cache[route] = p.energy(route, t) + (weight * risk(p.features(route, t)) if risk is not None and p.req else 0)
        return cache[route]
    t = p.evaluate(current)
    ce = energy(current, t)
    best = current
    be = ce
    temperature = 50.0
    cooling = (0.05 / temperature) ** (1 / iterations)
    for _ in range(iterations):
        candidate = neighbour(current, p, rng)
        nt = p.evaluate(candidate)
        if nt is not None:
            e = energy(candidate, nt)
            delta = e - ce
            if delta <= 0 or rng.random() < math.exp(-delta / temperature):
                current, ce = (candidate, e)
            if e < be:
                best, be = (candidate, e)
        temperature *= cooling
    return best
