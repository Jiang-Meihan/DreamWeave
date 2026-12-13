"""Genetic Algorithm: selection, crossover and mutation."""
import math, random
from algorithms.greedy import greedy

def ga(p, seed, popsize=16, generations=15):
    rng = random.Random(seed)
    initial_route = greedy(p)
    best = initial_route
    bestkey = p.key(best, p.evaluate(best)) if best is not None else (math.inf, math.inf)

    def decode(genes):
        route = ()
        t = p.now
        origin = p.origin
        rest = p.first_rest
        for i in genes:
            nt = p.step(origin, i, t, rest)
            if nt <= p.end:
                route += (i,)
                t = nt
                origin = i
                rest = p.rest
            if p.mode == 'relaxed' and p.req.issubset(route):
                break
        return (route, t)

    def rank(genes):
        nonlocal best, bestkey
        r, t = decode(genes)
        missing = len(p.req - set(r))
        k = p.key(r, t)
        if missing == 0 and k < bestkey:
            best, bestkey = (r, k)
        return (missing,) + k
    pop = []
    if initial_route is not None:
        pop.append(list(initial_route) + [i for i in p.candidates if i not in initial_route])
    while len(pop) < popsize:
        r = list(p.candidates)
        rng.shuffle(r)
        if len(pop) % 2 == 0:
            r.sort(key=lambda i: i not in p.req)
        pop.append(r)
    scores = [rank(r) for r in pop]
    for _ in range(generations):
        elite = min(range(popsize), key=lambda i: scores[i])
        new = [pop[elite]]
        ns = [scores[elite]]

        def choose():
            return pop[min(rng.sample(range(popsize), 3), key=lambda i: scores[i])]
        while len(new) < popsize:
            a, b = (choose(), choose())
            n = len(a)
            if n > 1:
                l, r = sorted(rng.sample(range(n), 2))
                seg = a[l:r + 1]
                other = [i for i in b if i not in seg]
                child = other[:l] + seg + other[l:]
                if rng.random() < 0.25 and len(child) > 1:
                    x, y = rng.sample(range(len(child)), 2)
                    child[x], child[y] = (child[y], child[x])
            else:
                child = a.copy()
            new.append(child)
            ns.append(rank(child))
        pop, scores = (new, ns)
    return best
