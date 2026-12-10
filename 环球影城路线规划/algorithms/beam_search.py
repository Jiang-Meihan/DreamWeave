"""Beam search keeps at most width partial routes at each depth."""
from rules.route_cost import initial_state, extend, better, result
from rules.route_rules import is_goal
from algorithms.heuristics import required_lower_bound


def search(request, data, width=30):
    if width < 1:
        raise ValueError('Beam width must be positive')
    if request['closed_required']:
        return result(None, complete=True)
    beam = [initial_state(request)]
    best = None
    evaluations = 0
    while beam:
        children = []
        for state in beam:
            evaluations += 1
            if is_goal(state, request):
                if better(state, best, request):
                    best = state
                if request['mode'] == 'relaxed':
                    continue
            for i in request['candidates']:
                if i not in state['route']:
                    child = extend(state, i, request, data)
                    if child is not None:
                        children.append(child)
        # At equal depth, prefer covering required rides and promising short routes.
        children.sort(key=lambda s: (len(request['required'] - set(s['route'])),
            s['total'] + required_lower_bound(s, request, data), s['total']))
        beam = children[:width]
    return result(best, evaluations=evaluations)
