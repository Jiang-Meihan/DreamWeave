"""Experiment 1: chronological historical waiting-time prediction validation."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from rules.data_loader import load
from calculate_wait_times import fit_profiles, forecast, fit_noise
from rules.route_cost import Park

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output'
OUT.mkdir(exist_ok=True)

def write(name, rows):
    pd.DataFrame(rows).to_csv(OUT / name, index=False, encoding='utf-8-sig')

def metrics(y, p):
    y = np.array(y)
    p = np.array(p)
    e = p - y
    return dict(n=len(y), MAE=float(np.mean(abs(e))), RMSE=float(np.sqrt(np.mean(e ** 2))), within_5=float(np.mean(abs(e) <= 5)), within_10=float(np.mean(abs(e) <= 10)), within_15=float(np.mean(abs(e) <= 15)))

def evaluate_forecasts(arr, days, base, rho):
    buckets = {h: ([], [], []) for h in range(7)}
    for data, d in zip(arr, days):
        for k in range(21):
            pred = forecast(base[d], data[:, :k], rho, k)
            for h in range(min(7, 21 - k)):
                j = k + h
                ok = np.isfinite(data[:, j])
                y, static, dyn = buckets[h]
                y.extend(data[ok, j])
                static.extend(base[d, ok, j])
                dyn.extend(pred[ok, j])
    rows = []
    for h, (y, s, d) in buckets.items():
        for m, p in [('Historical average', s), ('Dynamic', d)]:
            rows.append(dict(horizon_min=h * 30, model=m, **metrics(y, p)))
    for m, i in [('Historical average', 1), ('Dynamic', 2)]:
        rows.append(dict(horizon_min='0–180', model=m, **metrics(sum([v[0] for v in buckets.values()], []), sum([v[i] for v in buckets.values()], []))))
    return rows

def choose_rho(arr, days, base):
    rows = []
    for r in [0, 0.3, 0.5, 0.7, 0.85, 0.95, 1.0]:
        result = evaluate_forecasts(arr, days, base, r)
        rows.append(dict(rho=r, **result[-1]))
    write('rho_validation.csv', rows)
    return min(rows, key=lambda x: x['MAE'])['rho']

def prepare():
    p, dates, days, arr, a, b = load()
    park = Park(p)
    base = fit_profiles(arr[:a], days[:a])
    rho = choose_rho(arr[a:b], days[a:b], base)
    write('forecast_test.csv', evaluate_forecasts(arr[b:], days[b:], base, rho))
    bank, scale = fit_noise(arr[:a], days[:a], base)
    split = []
    for name, l, r in [('train', 0, a), ('validation', a, b), ('test', b, len(dates))]:
        split.append(dict(split=name, days=r - l, start=str(dates[l].date()), end=str(dates[r - 1].date()), positive_records=int(np.isfinite(arr[l:r]).sum())))
    write('data_split.csv', split)
    print('Data split:', split, 'rho', rho, flush=True)
    return ((park, base, bank, scale, rho), days, a, b)



def validate_all_horizons(base, rho):
    """Evaluate all remaining time slots and specific current times."""
    _, dates, days, arr, _, b = load()
    buckets={h:([],[],[]) for h in range(21)}
    origins={k:([],[],[]) for k in [0,2,4,8,10,12,16,18,19,20]}
    for data,d in zip(arr[b:],days[b:]):
        for k in range(21):
            pred=forecast(base[d],data[:,:k],rho,k)
            for j in range(k,21):
                ok=np.isfinite(data[:,j]); triple=(data[ok,j],base[d,ok,j],pred[ok,j])
                for target,values in zip(buckets[j-k],triple):target.extend(values)
                if k in origins:
                    for target,values in zip(origins[k],triple):target.extend(values)
    rows=[]
    for h,(y,s,d) in buckets.items():
        for name,p in [('Historical average',s),('Dynamic',d)]:rows.append(dict(horizon_min=h*30,model=name,**metrics(y,p)))
    for name,i in [('Historical average',1),('Dynamic',2)]:
        rows.append(dict(horizon_min='0–600',model=name,**metrics(sum([v[0] for v in buckets.values()],[]),sum([v[i] for v in buckets.values()],[]))))
    write('forecast_all_horizons.csv',rows)
    rows=[]
    for k,(y,s,d) in origins.items():
        for name,p in [('Historical average',s),('Dynamic',d)]:rows.append(dict(clock=f'{10+k//2:02}:{(k%2)*30:02}',model=name,**metrics(y,p)))
    write('forecast_by_clock.csv',rows)


def main():
    ctx, _, _, _ = prepare()
    _, base, bank, scale, rho = ctx
    validate_all_horizons(base, rho)
    np.savez(OUT / "forecast_model.npz", base=base, bank=bank, scale=scale, rho=rho)
    print(pd.read_csv(OUT / "forecast_test.csv").to_string(index=False))


if __name__ == "__main__":
    main()
