"""Compare seven imported algorithms under identical simulated visit conditions."""
import argparse
import random
import json
import sys
import pickle
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from rules.data_loader import SLOTS, load_park_map
from calculate_wait_times import forecast, random_day, SimulationClock
from rules.route_cost import Problem
from rules.route_rules import select_candidates
from validation.prediction_validation import OUT, write, evaluate_forecasts, prepare
from sklearn.metrics import accuracy_score, balanced_accuracy_score, recall_score, precision_score
from algorithms.simulated_annealing import initial, neighbour
from algorithms import sa_decision_tree, sa_mlp

# Import each algorithm directly. This file does not implement search algorithms.
from algorithms.greedy import greedy
from algorithms.dfs_pruning import search as dfs_pruning
from algorithms.a_star import search as a_star
from algorithms.genetic_algorithm import ga
from algorithms.simulated_annealing import sa
from algorithms.sa_decision_tree import search as sa_dt
from algorithms.sa_mlp import search as search_sa_mlp

NAMES = ['Greedy', 'DFS + Pruning', 'A*', 'GA', 'SA', 'SA + Decision Tree', 'SA + MLP']
SEEDS = [11, 42, 101, 2026]


def run_algorithm(p, name, seed, dt, nn):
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
        return sa_dt(p, seed, dt), False
    if name == 'SA + MLP':
        return search_sa_mlp(p, seed, nn), False
    raise ValueError('Unknown algorithm: ' + name)

def make_case(case, seed, weekday, mode):
    rng = random.Random(seed)
    start, end = [(600, 780), (600, 840), (600, 960), (600, 1200), (720, 1080), (840, 1200), (630, 930), (900, 1200)][case % 8]
    n = [3, 5, 7, 5][case // 8 % 4]
    must = rng.sample(range(17), n)
    if case % 2 == 0 and all((i < 14 for i in must)):
        must[-1] = 14 + rng.randrange(3)
    return dict(case=case, world_seed=seed, weekday=int(weekday), mode=mode, start=start, end=end, must=tuple(sorted(must)))

def samples(ctx, days, seed0, nworlds):
    park, base, bank, scale, rho = ctx[:5]
    rng = random.Random(seed0)
    X = []
    y = []
    for ix in range(nworlds):
        d = int(days[ix % len(days)])
        points = random_day(base[d], bank, scale, seed0 + ix)
        clock = SimulationClock(points)
        actual = park.tables(clock.actual())
        for mode in ['full', 'relaxed']:
            case = make_case(ix, rng.randrange(100000000), d, mode)
            now = case['start']
            end = case['end']
            must = set(case['must'])
            cand = tuple(range(17))
            if ix % 3 == 0 and end - now > 100:
                now += 30
            p = Problem(park, park.tables(clock.predict(base[d], rho, now)), now, end, park.entrance, must, cand, mode)
            real = Problem(park, actual, now, end, park.entrance, must, cand, mode)
            route = initial(p, rng)
            if route is None:
                continue
            seen = set()
            for j in range(100):
                if j % 4 == 0:
                    r = list(must)
                    rng.shuffle(r)
                    r = tuple(r)
                    if mode == 'full':
                        for i in rng.sample([i for i in cand if i not in must], rng.randrange(0, 6)):
                            pos = rng.randrange(len(r) + 1)
                            r = r[:pos] + (i,) + r[pos:]
                else:
                    r = neighbour(route, p, rng)
                t = p.evaluate(r)
                if t is None:
                    continue
                route = r
                if r in seen:
                    continue
                seen.add(r)
                last = max((j for j, i in enumerate(r) if i in must))
                prefix = r[:last + 1]
                label = int(real.evaluate(prefix) is None)
                X.append(p.features(r, t))
                y.append(label)
    return (np.array(X), np.array(y))

def train_models(ctx, train_days, val_days, test_days):
    X, y = samples(ctx, train_days, 100000, 100)
    V, z = samples(ctx, val_days, 200000, 36)
    rng = np.random.default_rng(31)
    n = min((y == 0).sum(), (y == 1).sum())
    ix = np.concatenate([rng.choice(np.flatnonzero(y == c), n, replace=False) for c in [0, 1]])
    rng.shuffle(ix)
    Xb = X[ix]
    yb = y[ix]
    tree, depth, rows = sa_decision_tree.train(Xb, yb, V, z)
    mlp, mlp_row = sa_mlp.train(Xb, yb, V, z)
    rows.append(mlp_row)
    write('risk_validation.csv', rows)
    T, u = samples(ctx, test_days, 250000, 40)
    testrows = []
    for label, pred in [('ID3', sa_decision_tree.predict_batch(tree, T)), ('MLP', sa_mlp.predict(mlp, T))]:
        testrows.append(dict(model=label, n=len(u), risk_count=int(u.sum()), accuracy=accuracy_score(u, pred), balanced_accuracy=balanced_accuracy_score(u, pred), risk_recall=recall_score(u, pred, zero_division=0), risk_precision=precision_score(u, pred, zero_division=0)))
    write('risk_test.csv', testrows)
    write('risk_data_counts.csv', [dict(train=len(y), train_risk=int(y.sum()), balanced=len(yb), validation=len(z), validation_risk=int(z.sum()), selected_depth=depth)])
    dt = sa_decision_tree.prediction_table(tree)
    nn = sa_mlp.prediction_table(mlp)
    with (OUT / 'risk_models.pkl').open('wb') as f:
        pickle.dump((tree, mlp, dt, nn), f)
    (OUT / 'id3_tree.json').write_text(json.dumps(tree, indent=2))
    print('Risk trained', len(y), len(z), 'depth', depth, flush=True)
    return (dt, nn)

CTX = None

def init_worker(ctx):
    global CTX
    CTX = ctx

def replay(case, name, seed, clock, actual, pred_cache, ctx):
    park, base, bank, scale, rho, dt, nn = ctx
    now = case['start']
    end = case['end']
    origin = park.entrance
    required = set(case['must'])
    done = []
    excluded = set(case.get('closed', ()))
    capped = 0
    status = 'OK'
    steps = []
    while now < end:
        remaining = required - set(done)
        if case['mode'] == 'relaxed' and (not remaining):
            break
        k = (now - 600) // 30
        if k not in pred_cache:
            curve = clock.predict(base[case['weekday']], rho, now)
            pred_cache[k] = (park.tables(curve), curve)
        tables, curve = pred_cache[k]
        cand = select_candidates(case['mode'], remaining, excluded, done, curve, now)
        if not remaining.issubset(cand):
            status = 'NO_FEASIBLE_ROUTE_FOUND'
            break
        if not cand:
            break
        p = Problem(park, tables, now, end, origin, remaining, cand, case['mode'], bool(done))
        r, limited = run_algorithm(p, name, seed + len(done) * 7919, dt, nn)
        capped += int(limited)
        if not r:
            if remaining:
                status = 'NO_FEASIBLE_ROUTE_FOUND'
            break
        i = r[0]
        rest = p.first_rest
        depart = now + rest
        if depart > end:
            status = 'DEADLINE'
            break
        a = depart + int(park.walk[origin, i])
        idx = depart - 600
        if a > end or (i < 14 and a >= 1170):
            now = end
            status = 'DEADLINE'
            break
        wait = actual[1][origin][i][idx]
        finish = actual[0][origin][i][idx]
        if case['mode'] == 'relaxed' and i not in remaining and (wait > 20):
            now = a
            origin = i
            excluded.add(i)
            continue
        if finish > end:
            now = end
            status = 'DEADLINE'
            break
        steps.append((i, a, wait, finish))
        done.append(i)
        now = finish
        origin = i
    success = required.issubset(done)
    if success:
        status = 'OK'
    elif status == 'OK':
        status = 'NO_FEASIBLE_ROUTE_FOUND'
    return dict(**{k: v for k, v in case.items() if k not in ('must', 'closed')}, must='; '.join((park.names[i] for i in case['must'])), closed='; '.join((park.names[i] for i in case.get('closed', ()))), algorithm=name, algorithm_seed=seed, success=int(success), required_done=len(required & set(done)), required_count=len(required), completed=len(done), total_min=now - case['start'], status=status, search_cap_hits=capped, route=' -> '.join((park.names[i] for i in done)), steps='; '.join((f'{park.names[i]} arrival {a // 60:02}:{a % 60:02} wait {w} finish {f // 60:02}:{f % 60:02}' for i, a, w, f in steps)))

def run_world(task):
    case_no, world_seed, weekday = task
    park, base, bank, scale, rho, dt, nn = CTX
    clock = SimulationClock(random_day(base[weekday], bank, scale, world_seed))
    actual = park.tables(clock.actual())
    pred_cache = {}
    rows = []
    for mode in ['full', 'relaxed']:
        case = make_case(case_no, world_seed, weekday, mode)
        case['closed'] = (4,) if case_no % 4 == 3 and 4 not in case['must'] else ()
        for name in NAMES:
            seeds = SEEDS if name not in NAMES[:3] else SEEDS[:1]
            for s in seeds:
                row = replay(case, name, s, clock, actual, pred_cache, CTX)
                rows.append(row)
                if name in NAMES[:3]:
                    for s2 in SEEDS[1:]:
                        rows.append(dict(row, algorithm_seed=s2))
    return rows

def summarize(rows):
    df = pd.DataFrame(rows)
    summary = []
    for mode in ['full', 'relaxed']:
        g = df[df['mode'] == mode]
        ix = ['case', 'algorithm_seed']
        ok = g.pivot(index=ix, columns='algorithm', values='success')
        common = ok.index[ok.eq(1).all(axis=1)]
        for name in NAMES:
            x = g[g.algorithm == name]
            s = x[x.success == 1]
            shared = x.set_index(ix).loc[common] if len(common) else x.iloc[:0]
            summary.append(dict(mode=mode, algorithm=name, runs=len(x), successes=int(x.success.sum()), success_rate=x.success.mean(), avg_completed_all=x.completed.mean(), avg_completed_success=s.completed.mean(), avg_time_success=s.total_min.mean(), common_success_runs=len(common), common_avg_time=shared.total_min.mean(), common_avg_completed=shared.completed.mean()))
    write('algorithm_summary.csv', summary)
    write('seed_summary.csv', df.groupby(['mode', 'algorithm', 'algorithm_seed']).agg(success_rate=('success', 'mean'), avg_completed=('completed', 'mean')).reset_index())

def check_routes(df):
    """Verify the recorded route constraints; not an optimality proof."""
    park = load_park_map()
    nodes = {n['nameEn']: n for n in park['nodes']}
    errors = []
    for r in df.itertuples():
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
    write('route_checks.csv',[dict(rows=len(df), errors=len(errors), checked='counts, distinct projects, required, deadline, closure, ride cutoff, show timing, optional queue limit')])
    if errors:
        raise AssertionError(errors[:10])
    print('Route checks passed:', len(df))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--worlds', type=int, default=64)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--reuse-models', action='store_true')
    args = ap.parse_args()
    if args.worlds < 1 or args.workers < 1:
        ap.error("worlds and workers must be positive")
    ctx, days, a, b = prepare()
    if args.reuse_models:
        with (OUT / 'risk_models.pkl').open('rb') as f:
            _, _, dt, nn = pickle.load(f)
    else:
        dt, nn = train_models(ctx, days[:a], days[a:b], days[b:])
    ctx = ctx + (dt, nn)
    tasks = [(i, 300000 + i * 137, (i // 8 + i % 8) % 8) for i in range(args.worlds)]
    park, base, bank, scale, rho = ctx[:5]
    generated = np.array([random_day(base[d], bank, scale, s) for _, s, d in tasks])
    write('forecast_simulation.csv', evaluate_forecasts(generated, np.array([d for _, s, d in tasks]), base, rho))
    np.savez(OUT / 'forecast_model.npz', base=base, bank=bank, scale=scale, rho=rho)
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker, initargs=(ctx,)) as pool:
        for i, r in enumerate(pool.map(run_world, tasks)):
            rows.extend(r)
            print(f'World {i + 1}/{args.worlds}: {len(rows)} rows', flush=True)
            write('algorithm_comparison.csv', rows)
    summarize(rows)
    check_routes(pd.read_csv(OUT / "algorithm_comparison.csv", keep_default_na=False))
    park, base, bank, scale, rho = ctx[:5]
    _, seed, day = tasks[0]
    points = random_day(base[day], bank, scale, seed)
    clock = SimulationClock(points)
    sample = []
    for i in range(14):
        for j, t in enumerate(SLOTS):
            row = dict(ride=park.names[i], time=f'{t // 60:02}:{t % 60:02}', simulated_actual=points[i, j], historical=base[day, i, j])
            for now in [600, 720, 900]:
                seen, k = clock.released(now)
                row[f'forecast_at_{now // 60:02}00'] = forecast(base[day], seen, rho, k)[i, j] if t >= now else np.nan
            sample.append(row)
    write('simulation_example.csv', sample)
if __name__ == '__main__':
    main()
