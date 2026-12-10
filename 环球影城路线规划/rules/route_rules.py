"""User input, candidate selection and common hard constraints."""
ENTRANCE = 'entrance_main'
RELAXED_OPTIONAL_WAIT = 20
MODES = ('relaxed', 'full')
MODE_REST = {'relaxed': 15, 'full': 0}


def attraction_ids(data, open_only=False):
    return [i for i, n in data['nodes'].items()
            if n['nodeType'] in ('ATTRACTION', 'SHOW')
            and (not open_only or i not in data['closed'])]


def to_minutes(text):
    parts = text.split(':')
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        raise ValueError('Enter a time in HH:MM format')
    hour, minute = map(int, parts)
    if not 0 <= hour < 24 or not 0 <= minute < 60:
        raise ValueError('Invalid clock time')
    return hour * 60 + minute


def clock(minutes):
    return f'{minutes // 60:02d}:{minutes % 60:02d}'


def make_request(data, start, end, must_play, mode, buffer=None):
    start, end = to_minutes(start), to_minutes(end)
    park = data['map']
    opening = to_minutes(park['parkOpenTime'])
    closing = to_minutes(park['parkCloseTime'])
    cutoff = to_minutes(park['rideQueueCutoffTime'])
    if not opening <= start < end <= closing:
        raise ValueError('Visit must be within 10:00-20:00')
    if mode not in MODES:
        raise ValueError('Invalid mode')
    if buffer is None:
        buffer = MODE_REST[mode]
    if type(buffer) is not int or buffer < 0 or (mode == 'full' and buffer != 0):
        raise ValueError('Buffer must be nonnegative; full mode uses zero')
    all_ids = attraction_ids(data)
    required = set(must_play)
    if not required or not required <= set(all_ids):
        raise ValueError('Select at least one valid must-play attraction')
    # Required rides are exempt from the low-wait rule. Optional shows
    # are checked at actual arrival time in extend().
    candidates = [i for i in all_ids if i not in data['closed'] and
                  (mode == 'full' or i in required or
                   data['nodes'][i]['nodeType'] == 'SHOW' or
                   data['waits'][i] <= RELAXED_OPTIONAL_WAIT)]
    return {'start': start, 'end': end, 'budget': end-start, 'cutoff': cutoff,
            'mode': mode, 'buffer': buffer, 'required': required,
            'candidates': candidates, 'closed_required': required & data['closed'],
            'optional_wait_limit': RELAXED_OPTIONAL_WAIT if mode == 'relaxed' else None}


def is_goal(state, request):
    return request['required'] <= set(state['route'])
