"""Experiment 2: compare seven algorithms using one website reference snapshot.
No generated queue times, no replay, and no actual route completion claims.
"""
import argparse
import pickle
import random
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
from calculate_wait_times import (read_usual_waittimes, save_usual_waittimes,
    read_reference_snapshot, load_forecast_model, reference_curve, SGT, minute_curve)
from rules.data_loader import load_park_map
from rules.route_cost import Park, Problem
from rules.route_rules import select_candidates
from validation.prediction_validation import OUT, write
from algorithms.greedy import greedy
from algorithms.dfs_pruning import search as dfs_pruning
from algorithms.a_star import search as a_star
from algorithms.genetic_algorithm import ga
from algorithms.simulated_annealing import sa
from algorithms.sa_decision_tree import search as sa_dt, guided_search as collect_samples, train_model as train_dt, DT
from algorithms.sa_mlp import search as sa_mlp, train_model as train_mlp, Network

NAMES = ['Greedy', 'DFS + Pruning', 'A*', 'GA', 'SA', 'SA + Decision Tree', 'SA + MLP']
SEEDS = [11, 42, 101, 2026]
SOURCE = 'website_hourly_reference_and_historical_profile'
MODEL_SOURCE = 'historical_profile_neighbour_improvement'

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
        return sa_mlp(p, curve, seed, nn), False
    raise ValueError('Unknown algorithm: ' + name)


def make_case(case_no, start, mode):
    # Random user preferences only, never random waiting-time data.
    case_seed = 300000 + case_no * 137
    rng = random.Random(case_seed)
    budget = [180, 240, 300, 360, 420, 480, 540, 600][case_no % 8]
    end = min(1200, start + budget)
    n = [3, 5, 7, 5][case_no // 8 % 4]
    must = rng.sample(range(17), n)
    if case_no % 2 == 0 and all(i < 14 for i in must):
        must[-1] = 14 + rng.randrange(3)
    return dict(case=case_no, case_seed=case_seed, mode=mode,
                start=start, end=end, must=tuple(sorted(must)))


def compare_route(case, name, seed, park, tables, curve, dt, nn, meta):
    now, end = case['start'], case['end']
    must = set(case['must'])
    candidates = select_candidates(case['mode'], must, set(), [], curve, now)
    p = Problem(park, tables, now, end, park.entrance, must, candidates, case['mode'])
    route, capped = run_algorithm(p, name, seed, dt, nn, curve)
    finish = p.evaluate(route) if route is not None else None
    if route is not None and (finish is None or not must.issubset(route)):
        raise AssertionError(f'{name} returned an invalid route: {route}')
    success = route is not None
    route = route or ()
    steps = []
    waiting = walking = rest_total = 0
    t, origin, rest = now, park.entrance, p.first_rest
    for i in route:
        depart = t + rest
        arrival = depart + int(park.walk[origin, i])
        wait = p.wait[origin][i][depart - 600]
        waiting += wait
        walking += int(park.walk[origin,i])
        rest_total += rest
        t = p.step(origin, i, t, rest)
        steps.append(f'{park.names[i]} arrival {arrival // 60:02}:{arrival % 60:02} wait {wait} finish {t // 60:02}:{t % 60:02}')
        origin, rest = i, p.rest
    return dict(**{k: v for k, v in case.items() if k != 'must'}, **meta,
                must='; '.join(park.names[i] for i in case['must']),
                closed='', algorithm=name, algorithm_seed=seed,
                success=int(success), required_done=len(must & set(route)),
                required_count=len(must), completed=len(route), total_min=t-now,
                optional_count=len(route)-len(must) if success else 0, waiting_min=waiting, walking_min=walking, burden_min=waiting+walking, rest_min=rest_total,
                status='PREDICTED_FEASIBLE' if success else 'NO_FEASIBLE_ROUTE_FOUND',
                search_cap_hits=int(capped), route=' -> '.join(park.names[i] for i in route),
                steps='; '.join(steps))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cases', type=int, default=64)
    ap.add_argument('--snapshot', type=Path,
                    help='Explicitly use one previously collected website reference CSV instead of making a new request.')
    ap.add_argument('--day-category', type=int, choices=range(8),
                    help='Override day category (0 Monday through 6 Sunday, 7 public holiday).')
    args = ap.parse_args()
    if args.cases < 1:
        ap.error('cases must be positive')
    if args.snapshot:
        rides, stamp = read_reference_snapshot(args.snapshot)
        acquisition = 'saved_website_reference'
    else:
        rides = read_usual_waittimes()
        stamp = datetime.now(SGT).replace(microsecond=0)
        save_usual_waittimes(rides, stamp)
        acquisition = 'new_website_reference'
    park = Park(load_park_map())
    base, _ = load_forecast_model()
    curve, day, matched, missing = reference_curve(base, park.names[:14], rides, stamp, args.day_category)
    start = stamp.hour * 60 + stamp.minute + int(stamp.second > 0 or stamp.microsecond > 0)
    if start >= 1200:
        ap.error('No remaining operating time for route comparison.')
    dt, nn = train_models(park, base)
    print('Comparing seven algorithms using predicted waiting times...', flush=True)
    meta = dict(snapshot_time=stamp.isoformat(), weekday=int(day), data_source=SOURCE,
                acquisition=acquisition, risk_model_source=MODEL_SOURCE,
                matched_rides=len(matched), missing_rides='; '.join(missing),
                operating_status='UNKNOWN_NOT_READ')
    tables = park.tables(curve)
    rows = []
    for i in range(args.cases):
        for mode in ['full', 'relaxed']:
            case = make_case(i, start, mode)
            for name in NAMES:
                seeds = SEEDS[:1] if name in NAMES[:3] else SEEDS
                for seed in seeds:
                    row = compare_route(case, name, seed, park, tables, curve, dt, nn, meta)
                    rows.append(row)
                    if name in NAMES[:3]:
                        rows.extend(dict(row, algorithm_seed=s) for s in SEEDS[1:])
        if (i + 1) % 16 == 0 or i + 1 == args.cases:
            print(f'Cases completed: {i+1}/{args.cases}', flush=True)
    write('algorithm_comparison.csv', rows)
    check_routes(pd.read_csv(OUT / 'algorithm_comparison.csv', keep_default_na=False))
    summarize(rows)

def train_models(park, base):
    """Separate training/validation user cases; no test routes used for training."""
    print('Training DT and MLP...', flush=True)
    tr, va = [], []
    for day in range(8):
        curve = minute_curve(base[day])
        tables = park.tables(curve)
        for j in range(24):
            for mode in ['full', 'relaxed']:
                case = make_case(1000 + day*32 + j, [600,660,720,780][j%4], mode)
                req = set(case['must'])
                cand = select_candidates(mode, req, set(), [], curve, case['start'])
                p = Problem(park, tables, case['start'], case['end'], park.entrance, req, cand, mode)
                collect_samples(p, curve, 11, iterations=120, collect=va if j>=20 else tr)
    X, y = zip(*tr)
    V, z = zip(*va)
    dt, dt_result = train_dt(X, y, V, z)
    mlp, mlp_result = train_mlp(X, y, V, z)
    for row in [dt_result, mlp_result]:
        row.update(training_samples=len(y), validation_samples=len(z))
    write('guidance_validation.csv', [dt_result, mlp_result])
    with (OUT / 'guidance_models.pkl').open('wb') as f:
        pickle.dump((dt.tree, mlp), f)
    return dt, Network(mlp)


def summarize(rows, names=NAMES, filename='algorithm_summary.csv'):
    """Compare only project count and equal-count route time on shared feasible cases."""
    df = pd.DataFrame(rows)
    summary = []
    for mode in ['full', 'relaxed']:
        g = df[(df['mode'] == mode) & df.algorithm.isin(names)]
        ix = ['case', 'algorithm_seed']
        metric = 'total_min' if mode == 'full' else 'burden_min'
        ok = g.pivot(index=ix, columns='algorithm', values='success')
        if set(ok.columns) != set(names) or ok.empty or ok.isna().any().any():
            raise ValueError('Missing paired algorithm results.')
        common = ok.index[ok.eq(1).all(axis=1)]
        shared = g.set_index(ix).loc[common].reset_index()
        equal = shared[shared.groupby(ix).completed.transform('nunique') == 1]
        mode_rows = []
        for name in names:
            c = shared[shared.algorithm == name]
            e = equal[equal.algorithm == name]
            mode_rows.append(dict(mode=mode, algorithm=name,
                                  avg_projects=c.completed.mean(),
                                  equal_count_time_min=e[metric].mean()))
        # Project count is primary; time only breaks a count tie.
        table = pd.DataFrame(mode_rows).sort_values(
            ['avg_projects', 'equal_count_time_min'], ascending=[False, True])
        summary.extend(table.to_dict('records'))
        time_label = 'Total time (min)' if mode == 'full' else 'Waiting + walking (min)'
        print(f'\n{mode.title()} Mode ({len(common)} common feasible cases; '
              f'{len(equal) // len(names)} equal-count cases)')
        display = table[['algorithm', 'avg_projects', 'equal_count_time_min']].copy()
        display.columns = ['Algorithm', 'Avg. projects', time_label]
        print(display.to_string(index=False, float_format=lambda x: f'{x:.4f}', na_rep='N/A'))
        if len(common) == 0:
            print('Best: N/A (no common feasible cases)')
            continue
        best = table[table.avg_projects == table.avg_projects.max()]
        if len(best) > 1 and best.equal_count_time_min.notna().all():
            best = best[best.equal_count_time_min == best.equal_count_time_min.min()]
        print('Best: ' + ' / '.join(best.algorithm))
    write(filename, summary)


def check_routes(df):
    """Verify the recorded route constraints; not an optimality proof."""
    park = load_park_map()
    nodes = {n['nameEn']: n for n in park['nodes']}
    errors = []
    for r in df.itertuples():
        if r.rest_min != (15*max(0,r.completed-1) if r.mode=='relaxed' else 0):
            errors.append((r.case,r.algorithm,'rest time'))
        route = r.route.split(' -> ') if r.route else []
        required = set(r.must.split('; '))
        if len(route) != r.completed or len(set(route)) != len(route):
            errors.append((r.case, r.algorithm, 'route count/duplicates'))
        if int(required.issubset(route)) != r.success or len(required & set(route)) != r.required_done:
            errors.append((r.case, r.algorithm, 'required count'))
        if not 0 <= r.total_min <= r.end-r.start:
            errors.append((r.case, r.algorithm, 'duration'))
        if set(route) & set(r.closed.split('; ')):
            errors.append((r.case, r.algorithm, 'closure'))
        for step in r.steps.split('; ') if r.steps else []:
            name, tail = step.rsplit(' arrival ', 1)
            arrival, tail = tail.split(' wait ')
            wait, finish = tail.split(' finish ')
            clock = lambda x: int(x.split(':')[0])*60+int(x.split(':')[1])
            a, f, w = clock(arrival), clock(finish), int(wait)
            n = nodes[name]
            if f > r.end or a < r.start or w < 0:
                errors.append((r.case, r.algorithm, 'step time'))
            if n['nodeType']=='ATTRACTION' and (a>=1170 or f != a+w+n['rideDurationMinutes']):
                errors.append((r.case, r.algorithm, 'ride rule'))
            if n['nodeType']=='SHOW' and not any(a<=s['latestArrivalMinute'] and f==s['endMinute'] and a+w==s['startMinute'] for s in n['showtimes']):
                errors.append((r.case, r.algorithm, 'show rule'))
            if r.mode=='relaxed' and name not in required and w>20:
                errors.append((r.case, r.algorithm, 'optional wait rule'))
    write('route_checks.csv',[dict(rows=len(df), errors=len(errors), checked='predicted counts, distinct projects, required, deadline, ride cutoff, fixed show timing, optional queue limit; actual status not checked')])
    if errors:
        raise AssertionError(errors[:10])


if __name__ == '__main__':
    main()
