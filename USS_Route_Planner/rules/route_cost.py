"""All algorithms use the same time calculation and route comparison."""
from rules.route_rules import ENTRANCE, is_goal


def initial_state(request):
    return {'route': (), 'steps': (), 'current': ENTRANCE, 'time': request['start'],
            'walking': 0, 'waiting': 0, 'riding': 0, 'buffer': 0, 'total': 0}


def extend(state, node_id, request, data):
    # Reject duplicates, closures and attractions outside the candidate set.
    if node_id not in request['candidates'] or node_id in state['route']:
        return None
    walking = data['walking'].get((state['current'], node_id))
    if walking is None:
        return None
    rest = request['buffer'] if state['route'] else 0
    depart = state['time'] + rest
    arrival = depart + walking
    node = data['nodes'][node_id]
    duration = node['rideDurationMinutes']
    if node['nodeType'] == 'SHOW':
        # The source schedule is replayed as a fixed simulated daily timetable.
        session = None
        for s in sorted(node['showtimes'], key=lambda x: x['startMinute']):
            if arrival <= s['latestArrivalMinute'] and s['endMinute'] <= request['end']:
                session = s
                break
        if session is None:
            return None
        start, finish = session['startMinute'], session['endMinute']
        duration = finish - start
        waiting = start - arrival
    else:
        if arrival >= request['cutoff']:
            return None
        waiting = data['waits'][node_id]
        start = arrival + waiting
        finish = start + duration
    # Optional rides/shows must be quiet in relaxed mode. The show wait
    # includes the required early arrival; required attractions are exempt.
    if (request['mode'] == 'relaxed' and node_id not in request['required']
            and waiting > request['optional_wait_limit']):
        return None
    if finish > request['end']:
        return None
    step = {'id': node_id, 'rest': rest, 'depart': depart, 'arrival': arrival,
            'start': start, 'finish': finish, 'walking': walking,
            'waiting': waiting, 'riding': duration}
    return {'route': state['route'] + (node_id,), 'steps': state['steps'] + (step,),
            'current': node_id, 'time': finish, 'walking': state['walking'] + walking,
            'waiting': state['waiting'] + waiting, 'riding': state['riding'] + duration,
            'buffer': state['buffer'] + rest, 'total': finish - request['start']}


def evaluate_route(route, request, data, require_goal=True):
    state = initial_state(request)
    for node_id in route:
        state = extend(state, node_id, request, data)
        if state is None:
            return None
    if require_goal and not is_goal(state, request):
        return None
    return state


def route_key(state, request):
    if request['mode'] == 'relaxed':
        return state['total'], -len(state['route'])
    return -len(state['route']), state['total']


def route_energy(state, request):
    """Scalar equivalent of route_key for simulated annealing."""
    if request['mode'] == 'relaxed':
        return state['total'] - len(state['route']) / (len(request['candidates']) + 1)
    return state['total'] - (request['budget'] + 1) * len(state['route'])


def better(state, best, request):
    return state is not None and (best is None or route_key(state, request) < route_key(best, request))


def result(best, complete=False, evaluations=0):
    if best is None:
        status = 'NO_FEASIBLE_ROUTE' if complete else 'SEARCH_FAILED'
    else:
        status = 'OK'
    return {'status': status, 'route': best, 'optimal': complete and best is not None,
            'evaluations': evaluations}
