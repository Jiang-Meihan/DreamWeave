"""A* priority search with admissible estimates and explicit goal entries."""
import heapq
from itertools import count
from rules.route_cost import initial_state, extend, better, result, route_key
from rules.route_rules import is_goal
from algorithms.heuristics import required_lower_bound, upper_count
from algorithms.greedy import search as greedy


def search(request, data, limit=100000):
    if request['closed_required']:
        return result(None, complete=True)

    def bound(state):
        if request['mode'] == 'relaxed':
            return (state['total'] + required_lower_bound(state, request, data),
                    -upper_count(state, request, data))
        return -upper_count(state, request, data), state['total']

    serial = count()
    root = initial_state(request)
    queue = [(bound(root), next(serial), False, root)]
    # Greedy is only a fallback at the search limit, never a branch filter.
    best = greedy(request, data)['route'] if request['mode'] == 'full' else None
    evaluations = 0
    stopped = False
    while queue:
        if evaluations >= limit or len(queue) >= limit:
            stopped = True
            break
        _, _, terminal, state = heapq.heappop(queue)
        if terminal:
            answer = result(state, complete=True, evaluations=evaluations)
            answer['limit_reached'] = False
            return answer
        evaluations += 1
        if is_goal(state, request):
            if better(state, best, request):
                best = state
            heapq.heappush(queue, (route_key(state, request), next(serial), True, state))
            if request['mode'] == 'relaxed':
                continue
        for i in request['candidates']:
            child = extend(state, i, request, data)
            if child is not None:
                heapq.heappush(queue, (bound(child), next(serial), False, child))
    answer = result(best, not stopped, evaluations)
    answer['limit_reached'] = stopped
    return answer
