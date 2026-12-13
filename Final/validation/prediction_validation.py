"""Experiment 1: chronological historical waiting-time prediction validation."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from rules.data_loader import load
from calculate_wait_times import fit_profiles, forecast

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
    base = fit_profiles(arr[:a], days[:a])
    rho = choose_rho(arr[a:b], days[a:b], base)
    write('forecast_test.csv', evaluate_forecasts(arr[b:], days[b:], base, rho))
    split = []
    for name, l, r in [('train', 0, a), ('validation', a, b), ('test', b, len(dates))]:
        split.append(dict(split=name, days=r - l, start=str(dates[l].date()), end=str(dates[r - 1].date()), positive_records=int(np.isfinite(arr[l:r]).sum())))
    write('data_split.csv', split)
    return base, rho



def main():
    base, rho = prepare()
    np.savez(OUT / "forecast_model.npz", base=base, rho=rho)
    result = pd.read_csv(OUT / "forecast_test.csv")
    print(f'Selected decay coefficient: {rho}')
    print('Historical test set (forecast horizons 0–180 min):')
    print(result.loc[result.horizon_min == "0–180", ['model', 'MAE', 'RMSE']]
          .to_string(index=False, float_format=lambda x: f'{x:.3f}'))


if __name__ == "__main__":
    main()
