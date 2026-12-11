"""Simulated annealing on complete feasible routes."""
import math
import random
from algorithms.greedy import search as greedy
from rules.route_cost import evaluate_route, better, result, route_energy


def search(request, data, iterations=4000, seed=42, temperature=50.0, cooling=0.998):
    if iterations < 1 or temperature <= 0 or not 0 < cooling < 1:
        raise ValueError('Invalid annealing parameters')
    if request['closed_required']:
        return result(None, complete=True)
    rng = random.Random(seed)
    initial = greedy(request, data)
    current = initial['route']
    evaluations = initial['evaluations']
    if current is None:
        # Greedy may miss a feasible ordering. Try shuffled required routes.
        required = [i for i in request['candidates'] if i in request['required']]
        for _ in range(200):
            rng.shuffle(required)
            current = evaluate_route(required, request, data)
            evaluations += 1
            if current is not None:
                break
    if current is None:
        return result(None, evaluations=evaluations)
    best = current

    for _ in range(iterations):
        route = list(current['route'])
        actions = ['swap', 'move']
        actions += ['add', 'remove', 'replace']
        action = rng.choice(actions)
        unused = [i for i in request['candidates'] if i not in route]
        optional = [i for i in route if i not in request['required']]
        if action == 'swap' and len(route) >= 2:
            a, b = rng.sample(range(len(route)), 2)
            route[a], route[b] = route[b], route[a]
        elif action == 'move' and len(route) >= 2:
            a, b = rng.sample(range(len(route)), 2)
            route.insert(b, route.pop(a))
        elif action == 'add' and unused:
            route.insert(rng.randrange(len(route)+1), rng.choice(unused))
        elif action == 'remove' and optional:
            route.remove(rng.choice(optional))
        elif action == 'replace' and optional and unused:
            route[route.index(rng.choice(optional))] = rng.choice(unused)
        candidate = evaluate_route(route, request, data)
        evaluations += 1
        if candidate is not None:
            delta = route_energy(candidate, request) - route_energy(current, request)
            if delta <= 0 or rng.random() < math.exp(-delta / temperature):
                current = candidate
                if better(current, best, request):
                    best = current
        temperature = max(0.01, temperature * cooling)
    answer = result(best, evaluations=evaluations)
    answer['seed'] = seed
    return answer
