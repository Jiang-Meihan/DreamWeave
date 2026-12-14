"""Experiment 2: paired route comparison with historical simulated observations."""
import argparse
import random
import sys
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
from calculate_wait_times import fit_profiles, forecast, minute_curve
from rules.data_loader import load_park_map, load
from rules.route_cost import Park, Problem
from rules.route_rules import select_candidates
from validation.prediction_validation import OUT, write, choose_rho
from algorithms.greedy import greedy
from algorithms.dfs_pruning import search as dfs_pruning
from algorithms.a_star import search as a_star
from algorithms.genetic_algorithm import ga
from algorithms.simulated_annealing import sa
from algorithms.sa_decision_tree import search as sa_dt, guided_search as collect_samples, train_model as train_dt, DT
from algorithms.sa_mlp import (
    Network, ZONE_TIME_TOLERANCE, group_zone_stops, preferred_route,
    guided_search as time_only_mlp, search as sa_mlp, train_model as train_mlp,
)

ZONE_MLP = 'SA + MLP (Zone-aware)'
NAMES = ['Greedy', 'DFS + Pruning', 'A*', 'GA', 'SA', 'SA + Decision Tree', 'SA + MLP', ZONE_MLP]
SEEDS = [11, 42, 101, 2026]
ZONE_PROPOSALS = 64
SOURCE = 'heldout_historical_simulated_observations'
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
        return time_only_mlp(p, curve, seed, model=nn)[0], False
    if name == ZONE_MLP:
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


def refine_zones(p, route, finish):
    """Give every baseline the same zone regrouping budget and tolerance."""
    rng = random.Random(2026)
    feasible = {route: finish}
    candidates = [route]
    tried = {route}
    for _ in range(ZONE_PROPOSALS):
        proposal = group_zone_stops(rng.choice(candidates), p.park.zones, rng)
        if proposal is None or proposal in tried:
            continue
        tried.add(proposal)
        proposed_finish = p.evaluate(proposal)
        if proposed_finish is not None:
            feasible[proposal] = proposed_finish
            candidates.append(proposal)
    return preferred_route(p, feasible, ZONE_TIME_TOLERANCE)


def compare_route(case, name, seed, park, tables, curve, dt, nn, meta, *, zones_for_all=False):
    now, end = case['start'], case['end']
    must = set(case['must'])
    candidates = select_candidates(case['mode'], must, set(), [], curve, now)
    p = Problem(park, tables, now, end, park.entrance, must, candidates, case['mode'])
    route, capped = run_algorithm(p, name, seed, dt, nn, curve)
    finish = p.evaluate(route) if route is not None else None
    if route is not None and (finish is None or not must.issubset(route)):
        raise AssertionError(f'{name} returned an invalid route: {route}')
    success = route is not None
    if success and zones_for_all:
        route = refine_zones(p, route, finish)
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
                zone_reentries=park.zone_reentries(route) if success else None,
                search_cap_hits=int(capped), route=' -> '.join(park.names[i] for i in route),
                steps='; '.join(steps))


def select_dates(dates, days, arr, test_start, seed):
    rng = random.Random(seed)
    selected = []
    for day in range(8):
        eligible = [i for i in range(test_start, len(dates))
                    if days[i] == day and np.isfinite(arr[i, :, :3]).any()]
        selected.extend(rng.sample(eligible, min(2, len(eligible))))
    return selected


def run_day(job):
    number, stamp, day, observed, base, rho, raw_map, dt, nn, cases, zones_for_all = job
    names = NAMES[:-1] if zones_for_all else NAMES
    park = Park(raw_map)
    start = 660  # 11:00, current slot included
    k = (start - 600) // 30 + 1
    released = observed[:, :k].copy()
    curve = minute_curve(forecast(base[day], released, rho, k))
    tables = park.tables(curve)
    rows = []
    covered = int(np.isfinite(released).any(axis=1).sum())
    meta = dict(scenario=number, snapshot_time=stamp+'T11:00:00+08:00', weekday=day,
                data_source=SOURCE, acquisition='historical_test_observation',
                risk_model_source=MODEL_SOURCE, matched_rides=covered,
                missing_rides='; '.join(park.names[i] for i in range(14) if not np.isfinite(released[i]).any()),
                operating_status='UNKNOWN_NOT_READ',
                routing_policy='shared_zone_refinement_20min' if zones_for_all else 'algorithm_default')
    for j in range(cases):
        # With eight cases per date, all 64 original cases are used twice across 16 dates.
        i = 8*((j+number)%8)+j%8 if cases == 8 else j
        for mode in ['full', 'relaxed']:
            case = make_case(i, start, mode)
            for name in names:
                seeds = SEEDS[:1] if name in NAMES[:3] else SEEDS
                for seed in seeds:
                    row = compare_route(case, name, seed, park, tables, curve, dt, nn, meta,
                                        zones_for_all=zones_for_all)
                    rows.append(row)
                    if name in NAMES[:3]:
                        rows.extend(dict(row, algorithm_seed=s) for s in SEEDS[1:])
    return rows, dict(scenario=number, date=stamp, weekday=day, start='11:00',
                      observed_rides=covered, current_slot_rides=int(np.isfinite(released[:, -1]).sum()),
                      rho=rho, cases=cases)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cases', type=int, default=8, help='User cases per historical date')
    ap.add_argument('--date-seed', type=int, default=2026)
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--zones-for-all', action='store_true',
                    help='Apply the same 20-minute zone refinement to all seven base algorithms')
    args = ap.parse_args()
    if args.cases < 1 or args.workers < 1:
        ap.error('cases and workers must be positive')
    raw_map, dates, days, arr, a, b = load()
    park = Park(raw_map)
    base = fit_profiles(arr[:a], days[:a])
    rho = choose_rho(arr[a:b], days[a:b], base)
    selected = select_dates(dates, days, arr, b, args.date_seed)
    if not selected:
        raise ValueError('No usable held-out dates')
    dt, nn = train_models(park, base)
    jobs = [(n, str(dates[i].date()), int(days[i]), arr[i], base, rho,
             raw_map, dt, nn, args.cases, args.zones_for_all) for n,i in enumerate(selected)]
    rows, scenarios = [], []
    if args.workers == 1:
        for job in jobs:
            r, meta = run_day(job)
            rows.extend(r); scenarios.append(meta)
            print('Date completed:', meta['date'], flush=True)
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for r, meta in pool.map(run_day, jobs):
                rows.extend(r); scenarios.append(meta)
                print('Date completed:', meta['date'], flush=True)
    write('historical_scenarios.csv', scenarios)
    if args.zones_for_all:
        filename = 'all_zone_algorithm_comparison.csv'
        write(filename, rows)
        check_routes(pd.read_csv(OUT / filename, keep_default_na=False))
        summarize(rows, NAMES[:-1], 'all_zone_algorithm_summary.csv', rank_by_mode=True)
    else:
        write('algorithm_comparison.csv', rows)
        check_routes(pd.read_csv(OUT / 'algorithm_comparison.csv', keep_default_na=False))
        summarize(rows)
        summarize(rows, ['SA + MLP', ZONE_MLP], 'zone_routing_comparison.csv')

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
    return dt, Network(mlp)


def summarize(rows, names=NAMES, filename='algorithm_summary.csv', *, data_source=None,
              rank_by_mode=False):
    """Compare paired feasible routes and control for stop count in cost metrics."""
    df = pd.DataFrame(rows)
    summary = []
    for mode in ['full', 'relaxed']:
        g = df[(df['mode'] == mode) & df.algorithm.isin(names)]
        ix = ['scenario', 'case', 'algorithm_seed']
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
            row = dict(mode=mode, algorithm=name,
                       success_rate=g.loc[g.algorithm == name, 'success'].mean(),
                       common_feasible_pairs=len(common), equal_count_pairs=len(e),
                       avg_projects=c.completed.mean(), equal_count_time_min=e[metric].mean(),
                       equal_count_walk_min=e.walking_min.mean())
            if 'zone_reentries' in e:
                row['equal_count_zone_reentries'] = pd.to_numeric(e.zone_reentries).mean()
            mode_rows.append(row)
        table = pd.DataFrame(mode_rows)
        if rank_by_mode:
            column = 'avg_projects' if mode == 'full' else 'equal_count_time_min'
            ascending = mode == 'relaxed'
            table['rank'] = table[column].rank(method='min', ascending=ascending).astype('Int64')
            table = table.sort_values('rank', kind='stable')
        else:
            table = table.sort_values(['avg_projects', 'equal_count_time_min'],
                                      ascending=[False, True])
        summary.extend(table.to_dict('records'))
        time_label = 'Total time (min)' if mode == 'full' else 'Waiting + walking (min)'
        print(f'\n{mode.title()} Mode ({len(common)} common feasible cases; '
              f'{len(equal) // len(names)} equal-count cases)')
        labels = {'algorithm': 'Algorithm', 'success_rate': 'Success rate',
                  'avg_projects': 'Avg. projects', 'equal_count_time_min': time_label,
                  'equal_count_walk_min': 'Walking (min)'}
        if 'equal_count_zone_reentries' in table:
            labels['equal_count_zone_reentries'] = 'Zone re-entries'
        if rank_by_mode:
            labels = {'rank': 'Rank', **labels}
        display = table[list(labels)].rename(columns=labels)
        print(display.to_string(index=False, float_format=lambda x: f'{x:.4f}', na_rep='N/A'))
        if len(common) == 0:
            print('Best: N/A (no common feasible cases)')
            continue
        if rank_by_mode:
            best = table[table['rank'] == 1]
        else:
            best = table[table.avg_projects == table.avg_projects.max()]
            if len(best) > 1 and best.equal_count_time_min.notna().all():
                best = best[best.equal_count_time_min == best.equal_count_time_min.min()]
        print('Best: ' + (' / '.join(best.algorithm) or 'N/A'))
    if data_source is not None:
        for row in summary:
            row['data_source'] = data_source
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
