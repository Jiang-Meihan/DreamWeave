import argparse
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from calculate_wait_times import fit_profiles, forecast, minute_curve
from rules.data_loader import load
from rules.route_cost import Park, Problem
from rules.route_rules import select_candidates
from validation.prediction_validation import write, choose_rho
from algorithms.greedy import greedy
from algorithms.dfs_pruning import search as dfs_pruning
from algorithms.a_star import search as a_star
from algorithms.genetic_algorithm import ga
from algorithms.simulated_annealing import sa
from algorithms.sa_decision_tree import search as sa_dt, guided_search as collect_samples, train_model as train_dt
from algorithms.sa_mlp import (Network, group_zone_stops, preferred_route,
    ZONE_TIME_TOLERANCE, guided_search as time_only_mlp,
    train_model as train_mlp)

NAMES = ['Greedy', 'DFS + Pruning', 'A*', 'GA', 'SA',
         'SA + Decision Tree', 'SA + MLP']
SEEDS = [11, 42, 101, 2026]


def make_case(case_no, start, mode):
    seed = 300000 + case_no * 137
    rng = random.Random(seed)
    budget = 180 + 60 * (case_no % 8)
    n = [3, 5, 7, 5][case_no // 8 % 4]
    must = rng.sample(range(17), n)
    if case_no % 2 == 0 and all(i < 14 for i in must):
        must[-1] = rng.randrange(14, 17)
    return dict(case=case_no, mode=mode, start=start,
                end=min(1200, start + budget), must=tuple(sorted(must)))


def make_problem(park, tables, curve, case):
    must = set(case['must'])
    candidates = select_candidates(case['mode'], must, set(), [], curve, case['start'])
    return Problem(park, tables, case['start'], case['end'],
                   park.entrance, must, candidates, case['mode'])


def run_algorithm(p, name, seed, dt, nn, curve):
    if name == 'Greedy':
        return greedy(p), False
    if name == 'DFS + Pruning':
        return dfs_pruning(p)
    if name == 'A*':
        return a_star(p)
    if name == 'GA':
        return ga(p, seed), False
    if name == 'SA':
        return sa(p, seed), False
    if name == 'SA + Decision Tree':
        return sa_dt(p, curve, seed, dt), False
    if name == 'SA + MLP':
        return time_only_mlp(p, curve, seed, model=nn)[0], False
    raise ValueError(name)


def refine_zones(p, route, finish):
    rng = random.Random(2026)
    feasible = {route: finish}
    tried = {route}
    for _ in range(64):
        proposal = group_zone_stops(rng.choice(list(feasible)), p.park.zones, rng)
        if proposal is None or proposal in tried:
            continue
        tried.add(proposal)
        finish = p.evaluate(proposal)
        if finish is not None:
            feasible[proposal] = finish
    return preferred_route(p, feasible, ZONE_TIME_TOLERANCE)


def select_dates(dates, days, arr, test_start, seed):
    rng = random.Random(seed)
    selected = []
    for day in range(8):
        eligible = [i for i in range(test_start, len(dates))
                    if days[i] == day and np.isfinite(arr[i, :, :3]).any()]
        selected.extend(rng.sample(eligible, min(2, len(eligible))))
    return selected


def train_models(park, base):
    training, validation = [], []
    for day in range(8):
        curve = minute_curve(base[day])
        tables = park.tables(curve)
        for j in range(24):
            for mode in ['full', 'relaxed']:
                case = make_case(1000 + day * 32 + j, 600 + 60 * (j % 4), mode)
                p = make_problem(park, tables, curve, case)
                samples = training if j < 20 else validation
                collect_samples(p, curve, 11, iterations=120, collect=samples)
    X, y = zip(*training)
    V, z = zip(*validation)
    dt, dt_result = train_dt(X, y, V, z)
    mlp, mlp_result = train_mlp(X, y, V, z)
    for result in [dt_result, mlp_result]:
        result.update(training_samples=len(y), validation_samples=len(z))
    write('guidance_validation.csv', [dt_result, mlp_result])
    return dt, Network(mlp)


def validate_route(p, route, must, name):
    finish = p.evaluate(route)
    if finish is None or not must.issubset(route) or len(route) != len(set(route)):
        raise AssertionError(f'{name}: invalid route {route}')
    return finish


def compare_route(case, name, seed, park, tables, curve, dt, nn, meta):
    p = make_problem(park, tables, curve, case)
    must = set(case['must'])
    route, _ = run_algorithm(p, name, seed, dt, nn, curve)
    success = route is not None
    if success:
        finish = validate_route(p, route, must, name)
        # Apply the same zone preference in both visiting modes.
        route = refine_zones(p, route, finish)
        validate_route(p, route, must, name)

    route = route or ()
    t = case['start']
    origin = park.entrance
    rest = p.first_rest
    waiting = 0
    walking = 0
    for i in route:
        depart = t + rest
        walking += int(park.walk[origin, i])
        waiting += p.wait[origin][i][depart - 600]
        t = p.step(origin, i, t, rest)
        origin = i
        rest = p.rest

    return {
        'scenario': meta['scenario'],
        'snapshot_time': meta['snapshot_time'],
        'case': case['case'],
        'algorithm_seed': seed,
        'mode': case['mode'],
        'algorithm': name,
        'must': '; '.join(park.names[i] for i in case['must']),
        'success': int(success),
        'completed': len(route),
        'total_min': t - case['start'],
        'burden_min': waiting + walking
    }


def summarize(rows, names=NAMES, filename='algorithm_summary.csv'):
    df = pd.DataFrame(rows)
    summary = []
    keys = ['scenario', 'case', 'algorithm_seed']
    for mode in ['full', 'relaxed']:
        g = df[(df['mode'] == mode) & df.algorithm.isin(names)]
        time_column = 'avg_total_time_min' if mode == 'full' else 'avg_waiting_walking_min'
        ok = g.pivot(index=keys, columns='algorithm', values='success')
        if set(ok.columns) != set(names) or ok.empty or ok.isna().any().any():
            raise ValueError('Missing paired algorithm results')
        common = ok.index[ok.eq(1).all(axis=1)]
        shared = g.set_index(keys).loc[common].reset_index()
        equal = shared[shared.groupby(keys).completed.transform('nunique') == 1]
        results = []
        for name in names:
            c = shared[shared.algorithm == name]
            e = equal[equal.algorithm == name]
            results.append(dict(mode=mode, algorithm=name,
                success_rate=g.loc[g.algorithm == name, 'success'].mean(),
                avg_projects=c.completed.mean(),
                avg_total_time_min=e.total_min.mean() if mode == 'full' else float('nan'),
                avg_waiting_walking_min=e.burden_min.mean() if mode == 'relaxed' else float('nan')))
        table = pd.DataFrame(results)
        table = table.sort_values(['avg_projects', time_column], ascending=[False, True])
        print('\n' + mode.title() + ' Mode')
        print(table.to_string(index=False, float_format=lambda x: f'{x:.4f}', na_rep='N/A'))
        summary.extend(table.to_dict('records'))
    write(filename, summary)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases', type=int, default=8)
    ap.add_argument('--date-seed', type=int, default=2026)
    args = ap.parse_args()
    if args.cases < 1:
        ap.error('cases must be positive')
    raw_map, dates, days, arr, a, b = load()
    park = Park(raw_map)
    base = fit_profiles(arr[:a], days[:a])
    rho = choose_rho(arr[a:b], days[a:b], base)
    selected = select_dates(dates, days, arr, b, args.date_seed)
    if not selected:
        raise ValueError('No usable held-out dates')
    dt, nn = train_models(park, base)
    rows, scenarios = [], []
    for number, i in enumerate(selected):
        day, stamp = int(days[i]), str(dates[i].date())
        released = arr[i, :, :3].copy()  # Historical observations available at 11:00
        curve = minute_curve(forecast(base[day], released, rho, 3))
        tables = park.tables(curve)
        covered = int(np.isfinite(released).any(axis=1).sum())
        meta = dict(scenario=number, snapshot_time=stamp + 'T11:00:00+08:00')
        for j in range(args.cases):
            case_no = 8*((j+number)%8)+j%8 if args.cases == 8 else j
            for mode in ['full', 'relaxed']:
                case = make_case(case_no, 660, mode)
                for name in NAMES:
                    seeds = SEEDS[:1] if name in NAMES[:3] else SEEDS
                    for seed in seeds:
                        row = compare_route(case, name, seed, park, tables, curve, dt, nn, meta)
                        rows.append(row)
                    if name in NAMES[:3]:
                        # Repeat the deterministic result for paired seed comparisons.
                        rows.extend(dict(row, algorithm_seed=s) for s in SEEDS[1:])
        scenarios.append(dict(scenario=number, date=stamp, weekday=day, start='11:00',
            observed_rides=covered, current_slot_rides=int(np.isfinite(released[:, -1]).sum()),
            rho=rho, cases=args.cases))
        print('Date completed:', stamp, flush=True)

    write('historical_scenarios.csv', scenarios)
    write('algorithm_comparison.csv', rows)
    summarize(rows)


if __name__ == '__main__':
    main()
