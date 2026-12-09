import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from algorithms.dfs import search, _search
from rules.data_loader import load_data
from rules.route_rules import make_request
from rules.route_cost import evaluate_route, route_key

BASE = ['revenge_of_the_mummy', 'battlestar_human', 'waterworld', 'accelerator']
LARGE = BASE + ['transformers', 'enchanted_airways', 'magic_potion_spin']
CASES = [
    ('R1', '16:00', BASE, 'relaxed'),
    ('R2', '18:00', LARGE, 'relaxed'),
    ('F1', '12:00', BASE[:2], 'full'),
    ('F2', '12:30', BASE[:2], 'full')
]


def compare(request, data):
    answers = []
    for pruning in [False, True]:
        answer = (search(request, data, limit=200000) if pruning else
                  _search(request, data, limit=200000, use_pruning=False))
        route = answer['route']
        if route is not None and evaluate_route(route['route'], request, data) != route:
            raise ValueError('Invalid route')
        answers.append(answer)
        print('\nPruning:', pruning)
        print('Visited states:', answer['evaluations'])
        print('Search limit reached:', answer.get('limit_reached', False))
        print('Optimality established:', answer['optimal'])
        if route is not None:
            print('Completed attractions:', len(route['route']))
            print('Total time (min):', route['total'])
            print('Route attractions:', ' -> '.join(route['route']))

    before, after = answers
    if before['evaluations'] > 0:
        reduction = (before['evaluations'] - after['evaluations']) / before['evaluations'] * 100
        print('\nVisited-state reduction (%):', round(reduction, 2))
    if before['route'] is not None and after['route'] is not None:
        same = route_key(before['route'], request) == route_key(after['route'], request)
        print('Same objective:', same)
        print('Same proven optimum:', same and before['optimal'] and after['optimal'])
    else:
        print('Route quality cannot be compared: at least one route is missing.')


def main():
    data = load_data('weekday', False)
    for label, end, must, mode in CASES:
        print('\n' + '=' * 50)
        print(label, mode, '10:00 -', end)
        print('Day: weekday | Closure: False | Must-play:', must)
        request = make_request(data, '10:00', end, must, mode)
        print('Buffer (min):', request['buffer'], '| Candidates:', len(request['candidates']))
        compare(request, data)


if __name__ == '__main__':
    main()
