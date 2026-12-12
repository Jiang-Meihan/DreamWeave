"""Common visit constraints and candidate selection for all seven algorithms."""
OPEN_TIME = 600
CLOSE_TIME = 1200
QUEUE_CUTOFF = 1170
RIDE_COUNT = 14
PROJECT_COUNT = 17
MODE_REST = {'relaxed': 15, 'full': 0}
RELAXED_OPTIONAL_WAIT = 20
MODES = ('relaxed', 'full')
ENTRANCE = 'entrance_main' 

def minutes(text):
    hour, minute = map(int, text.split(':'))
    if not 0 <= hour < 24 or not 0 <= minute < 60:
        raise ValueError('Invalid HH:MM')
    return hour * 60 + minute

def clock_text(t):
    return f'{t // 60:02d}:{t % 60:02d}'

def valid_visit(start, end):
    return OPEN_TIME <= start < end <= CLOSE_TIME

def valid_required(must, closed):
    return bool(must) and (must | closed) <= set(range(PROJECT_COUNT)) and not (must & closed)

def select_candidates(mode, required, closed, done, curve, now):
    # Required projects are exempt from the optional low-wait rule.
    return [i for i in range(PROJECT_COUNT) if i not in done and i not in closed
            and (mode == 'full' or i in required or i >= RIDE_COUNT
                 or curve[i, now - OPEN_TIME] <= RELAXED_OPTIONAL_WAIT)]
