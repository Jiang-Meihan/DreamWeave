"""Generate park_map.json from the six original map data files."""
import csv
import json
import math
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
OUTPUT = ROOT / 'output'
OPEN_TIME = '10:00'
CLOSE_TIME = '20:00'
QUEUE_CUTOFF = '19:30'
SHOW_BUFFER = 10
ENTRANCE = 'entrance_main'
SGT = timezone(timedelta(hours=8))

# Fixed project labels: ID, English name, zone, IP, theatre.
RIDES = [
    ('revenge_of_the_mummy', 'Revenge of the Mummy', 'ancient_egypt', 'mummy', False),
    ('battlestar_human', 'Battlestar Galactica: HUMAN', 'sci_fi_city', 'battlestar_galactica', False),
    ('battlestar_cylon', 'Battlestar Galactica: CYLON', 'sci_fi_city', 'battlestar_galactica', False),
    ('accelerator', 'Accelerator', 'sci_fi_city', 'sci_fi', False),
    ('transformers', 'TRANSFORMERS The Ride: The Ultimate 3D Battle', 'sci_fi_city', 'transformers', False),
    ('canopy_flyer', 'Canopy Flyer', 'lost_world', 'jurassic_park', False),
    ('dino_soarin', 'Dino-Soarin', 'lost_world', 'jurassic_park', False),
    ('jurassic_park_rapids', 'Jurassic Park Rapids Adventure', 'lost_world', 'jurassic_park', False),
    ('shrek_4d', 'Shrek 4-D Adventure', 'far_far_away', 'shrek', True),
    ('enchanted_airways', 'Enchanted Airways', 'far_far_away', 'shrek', False),
    ('puss_in_boots', "Puss In Boots' Giant Journey", 'far_far_away', 'puss_in_boots', False),
    ('magic_potion_spin', 'Magic Potion Spin', 'far_far_away', 'shrek', False),
    ('treasure_hunters', 'Treasure Hunters', 'ancient_egypt', 'mummy', False),
    ('lights_camera_action', 'Lights, Camera, Action! Hosted by Steven Spielberg', 'new_york', 'film', True),
]

# ID, source UUID, zone, IP, duration (min), capacity.
SHOWS = [
    ('waterworld', '980ecb1a-e0ee-475d-91a5-487c9a550927', 'lost_world', 'waterworld', 20, 3500),
    ('trolls', '74626398-1bc1-46c0-ab7f-cbfd3addc89f', 'hollywood', 'trolls', 25, 1500),
    ('donkey_live', 'e5bd8752-b340-4b58-8da5-08b9554f04fa', 'far_far_away', 'shrek', 15, None),
]
ZONES = [
    ('sci_fi_city', 'Sci-Fi City'), ('ancient_egypt', 'Ancient Egypt'),
    ('lost_world', 'The Lost World'), ('far_far_away', 'Far Far Away'),
    ('new_york', 'New York'), ('hollywood', 'Hollywood'),
]
IPS = [
    ('mummy', 'The Mummy / Ancient Egypt'),
    ('battlestar_galactica', 'Battlestar Galactica'), ('sci_fi', 'Sci-Fi'),
    ('transformers', 'TRANSFORMERS'), ('jurassic_park', 'Jurassic Park'),
    ('shrek', 'Shrek'), ('puss_in_boots', 'Puss in Boots'),
    ('film', 'Film'), ('waterworld', 'WaterWorld'), ('trolls', 'Trolls'),
]


def read_csv(filename):
    with open(DATA / filename, encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def read_json(filename):
    with open(DATA / filename, encoding='utf-8-sig') as file:
        return json.load(file)


def normalize(name):
    return ' '.join(name.strip().replace('’', "'").lower().split())


def clock(minutes):
    return f'{minutes // 60:02d}:{minutes % 60:02d}'


# 1. Read ride coordinates, distances and walking times.
def load_ride_data():
    names = {}
    for ride_id, en, zone, ip, theatre in RIDES:
        names[normalize(en)] = ride_id
    names['entrance'] = ENTRANCE
    names['shrek 4d'] = 'shrek_4d'
    names['lights, camera, action!'] = 'lights_camera_action'

    coordinates, distances, source_times, walking, durations = {}, {}, {}, {}, {}
    for row in read_csv('attractions_distances.csv'):
        a = names.get(normalize(row['Origin Name']))
        b = names.get(normalize(row['Destination Name']))
        if a is None or b is None or a == b or ENTRANCE in (a, b):
            continue
        for node_id, field in [(a, 'Origin Coordinates'), (b, 'Destination Coordinates')]:
            lat, lon = map(float, row[field].split(','))
            if node_id in coordinates and coordinates[node_id] != (lat, lon):
                raise ValueError('Inconsistent coordinates: ' + node_id)
            coordinates[node_id] = (lat, lon)
        distances[a, b] = int(row['Distance'].split()[0])
        source_times[a, b] = int(row['Duration'].split()[0])

    for row in read_csv('uss_attractions_walktime.csv'):
        a = names.get(normalize(row['Origin Name']))
        b = names.get(normalize(row['Destination Name']))
        if a is None or b is None or a == b or b == ENTRANCE:
            continue
        minutes = int(row['walktime'])
        if minutes <= 0 or minutes != int(row['Duration'].split()[0]):
            raise ValueError('Invalid walking time')
        if (a, b) in walking:
            raise ValueError('Duplicate walking connection')
        walking[a, b] = minutes

    for pair in distances:
        if source_times[pair] != walking[pair]:
            raise ValueError('Walking time differs between the two CSV files')

    for row in read_csv('uss_ride_details.csv'):
        ride_id = names[normalize(row['Ride'])]
        durations[ride_id] = (int(row['Duration (s)']), int(row['Additional Time']))
    return coordinates, distances, walking, durations


# 2. Build the 14 ride nodes.
def build_ride_nodes(coordinates, durations):
    nodes = []
    for ride_id, en, zone, ip, theatre in RIDES:
        lat, lon = coordinates[ride_id]
        ride, extra = durations[ride_id]
        nodes.append({
            'nodeId': ride_id, 'nameEn': en, 'nodeType': 'ATTRACTION',
            'ipId': ip, 'zoneId': zone, 'rideDurationMinutes': math.ceil((ride + extra) / 60),
            'isTheatre': theatre, 'openingTime': OPEN_TIME, 'closingTime': CLOSE_TIME,
            'queueCutoffTime': QUEUE_CUTOFF, 'rideDurationSeconds': ride,
            'additionalTimeSeconds': extra, 'totalDurationSeconds': ride + extra,
            'latitude': lat, 'longitude': lon,
        })
    return nodes


# 3. Read show coordinates and fixed showtimes from the JSON snapshots.
def build_show_nodes():
    entities, live = {}, {}
    for item in read_json('uss_entities.json')['children']:
        entities[item['id']] = item
    for item in read_json('uss_live_data.json')['liveData']:
        live[item['id']] = item

    nodes = []
    for sid, uuid, zone, ip, duration, capacity in SHOWS:
        entity, record = entities[uuid], live[uuid]
        sessions = []
        for item in record['showtimes']:
            dt = datetime.fromisoformat(item['startTime']).astimezone(SGT)
            start = dt.hour * 60 + dt.minute
            arrival, end = start - SHOW_BUFFER, start + duration
            sessions.append({
                'date': dt.date().isoformat(), 'startMinute': start,
                'latestArrivalMinute': arrival, 'endMinute': end,
                'startTime': clock(start), 'latestArrivalTime': clock(arrival), 'endTime': clock(end),
            })
        sessions.sort(key=lambda s: (s['date'], s['startMinute']))
        nodes.append({
            'nodeId': sid, 'nameEn': entity['name'], 'entityId': uuid,
            'nodeType': 'SHOW', 'zoneId': zone, 'ipId': ip,
            'latitude': entity['location']['latitude'], 'longitude': entity['location']['longitude'],
            'rideDurationMinutes': duration, 'showDurationMinutes': duration,
            'arrivalBufferMinutes': SHOW_BUFFER, 'capacity': capacity,
            'capacityLimited': capacity is not None, 'showtimes': sessions,
        })
    return nodes


# 4. Convert geographic coordinates into map display coordinates (0.05 to 0.95).
def set_display_coordinates(nodes):
    lats, lons = [], []
    for node in nodes:
        lats.append(node['latitude'])
        lons.append(node['longitude'])
    for node in nodes:
        x = (node['longitude'] - min(lons)) / (max(lons) - min(lons))
        y = (max(lats) - node['latitude']) / (max(lats) - min(lats))
        node['x'] = round(0.05 + 0.9 * x, 6)
        node['y'] = round(0.05 + 0.9 * y, 6)


# 5. Create directed edges; use the source walking times without recalculating them.
def build_edges(nodes, distances, walking):
    show_edges = {}
    for row in read_csv('uss_show_walktime.csv'):
        a, b = row['Origin ID'].strip(), row['Destination ID'].strip()
        if (a, b) in walking or (a, b) in show_edges:
            raise ValueError('Duplicate show walking connection')
        minutes = int(row['walktime'])
        if minutes <= 0 or minutes != int(row['Duration'].split()[0]):
            raise ValueError('Invalid show walking time')
        straight = row['Straight-line Distance (m)'].strip()
        show_edges[a, b] = {
            'walkingMinutes': minutes, 'straightLineDistanceMeters': float(straight) if straight else None,
        }
    ids = [node['nodeId'] for node in nodes]
    edges = []
    for a in [ENTRANCE] + ids:
        for b in ids:
            if a == b:
                continue
            pair = (a, b)
            edge = {'fromNodeId': a, 'toNodeId': b, 'distanceMeters': distances.get(pair)}
            if pair in show_edges:
                edge.update(show_edges[pair])
            else:
                edge['walkingMinutes'] = walking[pair]
            edges.append(edge)
    return edges


# 6. Combine the map data.
def build_map():
    coordinates, distances, walking, durations = load_ride_data()
    visits = build_ride_nodes(coordinates, durations) + build_show_nodes()
    set_display_coordinates(visits)
    entrance = {'nodeId': ENTRANCE, 'nameEn': 'Main Entrance',
                'nodeType': 'PUBLIC', 'ipId': None, 'zoneId': None, 'rideDurationMinutes': 0,
                'x': None, 'y': None, 'latitude': None, 'longitude': None}
    nodes = [entrance] + visits
    edges = build_edges(visits, distances, walking)
    dates = set()
    for node in visits:
        for session in node.get('showtimes', []):
            dates.add(session['date'])
    if len(nodes) != 18 or len(edges) != 289:
        raise ValueError('Expected 18 nodes and 289 directed edges')
    return {
        'schemaVersion': '1.6-uss-map-20-close', 'parkId': 'universal_studios_singapore',
        'graphType': 'DIRECTED_WEIGHTED_PAIRWISE', 'timeUnit': 'minute',
        'coordinateSystem': 'normalized_source_coordinates_north_up',
        'showScheduleDates': sorted(dates), 'showArrivalBufferMinutes': SHOW_BUFFER, 'showCount': len(SHOWS),
        'parkOpenTime': OPEN_TIME, 'parkCloseTime': CLOSE_TIME, 'rideQueueCutoffTime': QUEUE_CUTOFF,
        'rideQueueCutoffBufferMinutes': 30, 'nodes': nodes, 'edges': edges,
        'ipCategories': [{'ipId': i, 'nameEn': en} for i, en in IPS],
        'zones': [{'zoneId': i, 'nameEn': en} for i, en in ZONES],
    }


def main():
    park_map = build_map()
    OUTPUT.mkdir(exist_ok=True)
    with open(OUTPUT / 'park_map.json', 'w', encoding='utf-8') as file:
        json.dump(park_map, file, ensure_ascii=False, indent=2)
    print('Map generated:', OUTPUT / 'park_map.json')
    print('Nodes:', len(park_map['nodes']))
    print('Directed edges:', len(park_map['edges']))


if __name__ == '__main__':
    main()
