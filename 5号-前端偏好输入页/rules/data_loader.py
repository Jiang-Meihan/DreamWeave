"""Load generated map, average waits and optional closure scenario."""
import json
import math
from pathlib import Path
from openpyxl import load_workbook

OUTPUT = Path(__file__).resolve().parents[1] / 'output'
DAY_TYPES = ('weekday', 'weekend', 'public_holiday')


def read_json(path):
    with open(path, encoding='utf-8') as file:
        return json.load(file)


def normalize(name):
    return ' '.join(name.replace('’', "'").lower().split())


def load_data(day_type, closure=False):
    if day_type not in DAY_TYPES:
        raise ValueError('Invalid day type')
    park = read_json(OUTPUT / 'park_map.json')
    nodes = {n['nodeId']: n for n in park['nodes']}
    walking = {(e['fromNodeId'], e['toNodeId']): e['walkingMinutes']
               for e in park['edges']}
    book = load_workbook(OUTPUT / 'ride_average_waittimes.xlsx', read_only=True, data_only=True)
    try:
        rows = list(book.active.values)
    finally:
        book.close()
    column = DAY_TYPES.index(day_type) + 1
    expected = ('Ride', 'Weekday (min)', 'Weekend (min)', 'Public Holiday (min)')
    if tuple(rows[0]) != expected:
        raise ValueError('Unexpected waiting-time Excel columns')
    averages = {normalize(row[0]): row[column] for row in rows[1:] if row[0]}
    waits = {}
    for node_id, node in nodes.items():
        if node['nodeType'] == 'ATTRACTION':
            value = averages.get(normalize(node['nameEn']))
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError('Missing or invalid average wait: ' + node_id)
            waits[node_id] = math.ceil(value)
    closed = set()
    if closure:
        scenario = read_json(OUTPUT / 'ride_closure.json')
        closed = {a['attractionId'] for a in scenario['attractions'] if a['status'] == 'CLOSED'}
        if not closed <= nodes.keys():
            raise ValueError('Unknown closure ID')
    return {'map': park, 'nodes': nodes, 'walking': walking,
            'waits': waits, 'closed': closed}
