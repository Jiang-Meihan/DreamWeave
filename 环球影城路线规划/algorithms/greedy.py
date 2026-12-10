"""Greedy: choose the earliest finishing required ride; insert extras if possible."""
from rules.route_cost import initial_state, extend, evaluate_route, better, route_key, result
from rules.route_rules import is_goal


def search(request, data):
    if request['closed_required']:
        return result(None, complete=True)
    state = initial_state(request)
    evaluations = 0
    while not is_goal(state, request):
        choices = []
        for i in request['candidates']:
            if i in request['required'] and i not in state['route']:
                child = extend(state, i, request, data)
                evaluations += 1
                if child is not None:
                    choices.append(child)
        if not choices:
            return result(None, evaluations=evaluations)
        state = min(choices, key=lambda s: s['total'])
    # Insert extras at any position, only if they improve the mode objective.
    while True:
        best = None
        for i in request['candidates']:
            if i in state['route']:
                continue
            for pos in range(len(state['route'])+1):
                route = state['route'][:pos] + (i,) + state['route'][pos:]
                child = evaluate_route(route, request, data)
                evaluations += 1
                if better(child, state, request) and better(child, best, request):
                    best = child
        if best is None:
            break
        state = best
    return result(state, evaluations=evaluations)
