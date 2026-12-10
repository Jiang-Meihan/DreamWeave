"""Random controlled comparison of the six USS route algorithms.
Place this file in USS_Route_Planner/validation/.
Outputs contain only the user constraints and the returned route results.
"""
import argparse
import csv
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from algorithms import greedy, dfs, beam_search, a_star
from algorithms import simulated_annealing, genetic_algorithm
from rules.data_loader import load_data, DAY_TYPES
from rules.route_rules import make_request, MODES, attraction_ids
from rules.route_cost import evaluate_route, route_key

SIZES = (1, 3, 5, 7, 9)
WINDOWS = (
    ('10:00', '12:00'),
    ('10:00', '14:00'),
    ('10:00', '16:00'),
    ('10:00', '20:00'),
    ('12:00', '18:00'),
    ('14:00', '19:00'),
)
ALGORITHMS = (
    ('Greedy', greedy.search),
    ('DFS + Pruning', dfs.search),
    ('Beam Search', beam_search.search),
    ('A*', a_star.search),
    ('Simulated Annealing', simulated_annealing.search),
    ('Genetic Algorithm', genetic_algorithm.search),
)
OUTPUT = ROOT / 'output'
DATA = {}

FIELDS = (
    'Case', 'Mode', 'Day type', 'Simulated closure', 'Closed attractions',
    'Start time', 'End time', 'Rest between attractions (min)',
    'Must-play attractions', 'Optional wait limit (min)', 'Algorithm', 'Run',
    'Total route time (min)', 'Completed attractions', 'Route attractions',
    'Status', 'Runtime (ms)', 'Evaluations', 'Limit reached', 'Optimality established',
)


def load_all_data():
    # Read the same map, waits and closure file for every algorithm.
    for day in DAY_TYPES:
        for closure in (False, True):
            DATA[day, closure] = load_data(day, closure)


def generate_cases(reps, seed):
    rng = random.Random(seed)
    cases = []
    # Full factorial design: every mode/day/closure/size/window combination.
    for mode in MODES:
        for day in DAY_TYPES:
            for closure in (False, True):
                data = DATA[day, closure]
                ids = sorted(attraction_ids(data, open_only=True))
                for size in SIZES:
                    choices = list(combinations(ids, size))
                    if reps > len(choices):
                        raise ValueError('Too many distinct must-play sets for '
                                         f'{size} attractions: maximum {len(choices)}')
                    for start, end in WINDOWS:
                        # Sample without replacement within each condition.
                        for must in rng.sample(choices, reps):
                            cases.append((len(cases) + 1, mode, day, closure,
                                          start, end, must))
    return cases


def names(ids, data):
    return ' -> '.join(data['nodes'][i]['nameEn'] for i in ids)


def run_case(task):
    case, repeats, dfs_limit, astar_limit, algorithm_seed = task
    case_id, mode, day, closure, start, end, must = case
    data = DATA[day, closure]
    request = make_request(data, start, end, list(must), mode)
    conditions = {
        'Case': case_id,
        'Mode': mode,
        'Day type': day,
        'Simulated closure': 'Yes' if closure else 'No',
        'Closed attractions': names(sorted(data['closed']), data) or 'None',
        'Start time': start,
        'End time': end,
        'Rest between attractions (min)': request['buffer'],
        'Must-play attractions': '; '.join(data['nodes'][i]['nameEn'] for i in must),
        'Optional wait limit (min)': request['optional_wait_limit'] if request['optional_wait_limit'] is not None else 'None',
    }
    rows = []
    for name, search in ALGORITHMS:
        stochastic = name in ('Simulated Annealing', 'Genetic Algorithm')
        for repeat in range(repeats if stochastic else 1):
            options = {}
            if name == 'DFS + Pruning':
                options = {'limit': dfs_limit}
            elif name == 'Beam Search':
                options = {'width': 30}
            elif name == 'A*':
                options = {'limit': astar_limit}
            elif name == 'Simulated Annealing':
                options = {'iterations': 4000, 'seed': algorithm_seed + repeat}
            elif name == 'Genetic Algorithm':
                options = {'population_size': 40, 'generations': 100,
                           'crossover_rate': 0.9, 'mutation_rate': 0.25,
                           'seed': algorithm_seed + repeat}
            started = perf_counter()
            answer = search(request, data, **options)
            elapsed_ms = (perf_counter() - started) * 1000
            route = answer['route']
            # Never report a route that fails the shared hard constraints.
            if route is not None:
                checked = evaluate_route(route['route'], request, data)
                if checked is None or checked != route:
                    raise ValueError(f'Invalid returned route: case {case_id}, {name}')
                route = checked
            row = dict(conditions)
            row['Algorithm'] = name
            row['Run'] = repeat + 1
            row['Status'] = answer['status']
            row['Runtime (ms)'] = f'{elapsed_ms:.3f}'
            row['Evaluations'] = answer.get('evaluations', '')
            row['Limit reached'] = answer.get('limit_reached', 'N/A')
            row['Optimality established'] = answer.get('optimal', False)
            if route is None:
                row['Total route time (min)'] = ''
                row['Completed attractions'] = ''
                row['Route attractions'] = 'No route found.'
            else:
                row['Total route time (min)'] = route['total']
                row['Completed attractions'] = len(route['route'])
                row['Route attractions'] = names(route['route'], data)
            key = (1,) if route is None else (0,) + route_key(route, request)
            rows.append((key, row))
    # Best observed routes first; all stochastic runs remain in the output.
    rows.sort(key=lambda item: item[0])
    return [row for _, row in rows]


def write_case(rows, writer, report):
    first = rows[0]
    report.write('\n' + '=' * 72 + '\n')
    for field in FIELDS[:10]:
        report.write(f'{field}: {first[field]}\n')
    for row in rows:
        writer.writerow(row)
        report.write(f"\n{row['Algorithm']} (Run {row['Run']})\n")
        report.write(f"Status: {row['Status']} | Runtime: {row['Runtime (ms)']} ms | "
                     f"Evaluations: {row['Evaluations']} | Limit reached: {row['Limit reached']} | "
                     f"Optimality established: {row['Optimality established']}\n")
        if row['Route attractions'] == 'No route found.':
            report.write('No route found.\n')
        else:
            report.write(f"Total route time: {row['Total route time (min)']} min\n")
            report.write(f"Completed attractions: {row['Completed attractions']}\n")
            report.write(f"Route attractions: {row['Route attractions']}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reps', type=int, default=2,
                        help='Distinct random must-play sets per condition')
    parser.add_argument('--seed', default='20261209',
                        help='Scenario seed, or random for a fresh seed')
    parser.add_argument('--runs', type=int, default=10,
                        help='Runs per scenario for each of SA and GA')
    parser.add_argument('--algorithm-seed', type=int, default=42)
    parser.add_argument('--dfs-limit', type=int, default=200000)
    parser.add_argument('--astar-limit', type=int, default=100000)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--max-cases', type=int, default=None,
                        help='Optional random subset for a quick check')
    args = parser.parse_args()
    if min(args.reps, args.runs, args.workers, args.dfs_limit, args.astar_limit) < 1:
        parser.error('Counts and search limits must be positive.')
    if args.max_cases is not None and args.max_cases < 1:
        parser.error('--max-cases must be positive.')
    seed = random.SystemRandom().randrange(2**63) if args.seed.lower() == 'random' else int(args.seed)
    load_all_data()
    cases = generate_cases(args.reps, seed)
    if args.max_cases is not None and args.max_cases < len(cases):
        cases = sorted(random.Random(seed + 1).sample(cases, args.max_cases))
    tasks = [(case, args.runs, args.dfs_limit, args.astar_limit, args.algorithm_seed)
             for case in cases]
    stem = f'algorithm_comparison_v3_seed{seed}_cases{len(cases)}_runs{args.runs}_algseed{args.algorithm_seed}_dfs{args.dfs_limit}_astar{args.astar_limit}'
    OUTPUT.mkdir(exist_ok=True)
    with (OUTPUT / (stem + '.csv')).open('w', encoding='utf-8-sig', newline='') as f, \
         (OUTPUT / (stem + '.txt')).open('w', encoding='utf-8') as report:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        if args.workers == 1:
            for task in tasks:
                write_case(run_case(task), writer, report)
                f.flush()
                report.flush()
        else:
            # Windows-safe: workers load data once; the main process writes files.
            with ProcessPoolExecutor(max_workers=args.workers,
                                     initializer=load_all_data) as pool:
                for rows in pool.map(run_case, tasks):
                    write_case(rows, writer, report)
                    f.flush()
                    report.flush()


if __name__ == '__main__':
    main()
