"""Load the original park map and chronological historical data."""
from pathlib import Path
import numpy as np
import pandas as pd
import json
ROOT = Path(__file__).resolve().parents[1]
SLOTS = np.arange(600, 1201, 30)
MINUTES = np.arange(600, 1201)
HOLIDAYS = {2023: '01-01 01-02 01-22 01-23 01-24 04-07 04-22 05-01 06-02 06-29 08-09 09-01 11-12 11-13 12-25'.split(), 2024: '01-01 02-10 02-11 02-12 03-29 04-10 05-01 05-22 06-17 08-09 10-31 12-25'.split()}



def day_code(date):
    d = pd.Timestamp(date)
    return 7 if d.strftime('%m-%d') in HOLIDAYS.get(d.year, []) else d.dayofweek

def load():
    park = load_park_map()
    rides = [n for n in park['nodes'] if n['nodeType'] == 'ATTRACTION']
    normalize = lambda s: ' '.join(s.replace('’', "'").lower().split())
    mapping = {normalize(n['nameEn']): i for i, n in enumerate(rides)}
    df = pd.read_csv(ROOT / 'data/uss_30min_interval_avg_waittimes.csv')
    dt = pd.to_datetime(df['Date Time'])
    df['day'] = dt.dt.normalize()
    df['slot'] = dt.dt.hour * 60 + dt.dt.minute
    df['ride'] = df.Ride.map(lambda s: mapping[normalize(s)])
    dates = sorted(df.day.unique())
    arr = np.full((len(dates), 14, 21), np.nan)
    lookup = {d: i for i, d in enumerate(dates)}
    for r in df.itertuples():
        if r.Waittime > 0 and 600 <= r.slot <= 1200 and (r.slot % 30 == 0):
            arr[lookup[r.day], r.ride, (r.slot - 600) // 30] = r.Waittime
    weekdays = np.array([day_code(d) for d in dates])
    a = int(len(dates) * 0.6)
    b = int(len(dates) * 0.8)
    return (park, dates, weekdays, arr, a, b)

def load_park_map():
    return json.loads((ROOT / 'output/park_map.json').read_text(encoding='utf-8'))
