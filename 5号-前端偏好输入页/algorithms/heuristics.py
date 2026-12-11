"""Optimistic search estimates, not pruning decisions."""


def service_time(node_id, data):
    # Ignore walking and show waiting: this is an optimistic lower bound.
    return data['nodes'][node_id]['rideDurationMinutes'] + data['waits'].get(node_id, 0)


def required_lower_bound(state, request, data):
    remaining = request['required'] - set(state['route'])
    rests = len(remaining) if state['route'] else max(0, len(remaining)-1)
    lower = sum(service_time(i, data) for i in remaining) + rests * request['buffer']
    # A required show cannot finish earlier than its next reachable session,
    # even if walking and other activities take zero time.
    if request['mode'] == 'relaxed':
        for i in remaining:
            node = data['nodes'][i]
            if node['nodeType'] == 'SHOW':
                ends = [s['endMinute'] for s in node['showtimes']
                        if s['latestArrivalMinute'] >= state['time']
                        and s['endMinute'] <= request['end']]
                if not ends:
                    return request['budget'] + 1
                lower = max(lower, min(ends) - state['time'])
    return lower


def upper_count(state, request, data, deadline=None):
    # Even with zero walking and show waiting, only this many visits can fit.
    if deadline is None:
        deadline = request['end']
    remaining_time = deadline - state['time']
    count = len(state['route'])
    costs = sorted(service_time(i, data) for i in request['candidates'] if i not in state['route'])
    for cost in costs:
        if cost > remaining_time:
            break
        remaining_time -= cost
        count += 1
    return count

