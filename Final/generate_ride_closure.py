"""Create a simulated all-day closure without changing the map."""
import json
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent / 'output'
CLOSED_RIDES = ['transformers']


def main():
    with open(OUTPUT / 'park_map.json', encoding='utf-8') as file:
        park = json.load(file)
    ids = [n['nodeId'] for n in park['nodes'] if n['nodeType'] != 'PUBLIC']
    if not set(CLOSED_RIDES) <= set(ids):
        raise ValueError('Unknown closed attraction')
    scenario = {'scenarioId': 'ride_closure', 'baseScenarioId': 'normal_day',
                'openTime': park['parkOpenTime'], 'closeTime': park['parkCloseTime'],
                'queueCutoffTime': park['rideQueueCutoffTime'], 'attractions': []}
    for node_id in ids:
        scenario['attractions'].append({'attractionId': node_id,
            'status': 'CLOSED' if node_id in CLOSED_RIDES else 'OPEN'})
    with open(OUTPUT / 'ride_closure.json', 'w', encoding='utf-8') as file:
        json.dump(scenario, file, indent=2)
    print('Closure scenario generated:', CLOSED_RIDES)


if __name__ == '__main__':
    main()
