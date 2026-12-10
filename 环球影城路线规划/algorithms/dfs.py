"""Depth-first search with integrated safe pruning."""
from rules.route_cost import initial_state, extend, better, result
from rules.route_rules import is_goal
from algorithms.heuristics import required_lower_bound, upper_count


def _should_prune(state, best, request, data):
    lower = state['total'] + required_lower_bound(state, request, data)
    if lower > request['budget']:
        return True
    if best is None:
        return False
    if request['mode'] == 'relaxed':
        # Equal elapsed time can still improve the number of visits.
        upper = upper_count(state, request, data, best['time'])
        return (lower, -upper) >= (best['total'], -len(best['route']))
    upper = upper_count(state, request, data)
    return (-upper, state['total']) >= (-len(best['route']), best['total'])


def search(request, data, limit=200000):
    return _search(request, data, limit, use_pruning=True)


def _search(request, data, limit, use_pruning):
    """Private unpruned option used only for the ablation experiment."""
    if request['closed_required']:
        return result(None, complete=True)
    best = None
    # Required-first is only the traversal order; optional branches are
    # still searched before all required attractions are completed.
    candidates = request['candidates']
    if request['mode'] == 'relaxed':
        candidates = sorted(candidates, key=lambda i: i not in request['required'])
    evaluations = 0
    stopped = False

    def visit(state):
        nonlocal best, evaluations, stopped
        if evaluations >= limit:
            stopped = True
            return
        evaluations += 1
        if is_goal(state, request):
            if better(state, best, request):
                best = state
            if request['mode'] == 'relaxed':
                # Every additional activity increases elapsed time. Extras
                # that fill idle time are explored BEFORE reaching the goal.
                return
        if use_pruning and _should_prune(state, best, request, data):
            return
        for i in candidates:
            if i not in state['route']:
                child = extend(state, i, request, data)
                if child is not None:
                    visit(child)
                    if stopped:
                        return

    visit(initial_state(request))
    answer = result(best, not stopped, evaluations)
    answer['limit_reached'] = stopped
    return answer
