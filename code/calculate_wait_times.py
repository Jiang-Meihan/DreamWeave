import argparse
import csv
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import requests
from bs4 import BeautifulSoup
from rules.data_loader import SLOTS, MINUTES, load, day_code

URL = "https://waittimereport.com/parks/universal-studios-singapore/"
OUT = Path(__file__).resolve().parent / "output"
MODEL = OUT / "forecast_model.npz"
SGT = timezone(timedelta(hours=8))

def fit_profiles(arr, weekdays):
    fallback = np.nanmean(arr, axis=0)
    allride = np.nanmean(arr, axis=(0, 2))[:, None]
    fallback = np.where(np.isfinite(fallback), fallback, allride)
    base = np.array([np.nanmean(arr[weekdays == d], axis=0) for d in range(8)])
    return np.where(np.isfinite(base), base, fallback)

def forecast(base, released, rho, k):
    """k=number of completed half-hour slots. No access to later observations."""
    pred = base.copy()
    residual = np.zeros(14)
    last = np.full(14, -1)
    for j in range(k):
        ok = np.isfinite(released[:, j])
        pred[ok, j] = released[ok, j]
        residual[ok] = released[ok, j] - base[ok, j]
        last[ok] = j
    for j in range(k, 21):
        valid = last >= 0
        pred[valid, j] += residual[valid] * rho ** (j - last[valid])
    return np.clip(pred, 0, 180)

def minute_curve(points):
    return np.array([np.ceil(np.interp(MINUTES, SLOTS, row)).astype(int) for row in points])

def parse_usual_waittimes(html):
    soup = BeautifulSoup(html, "html.parser")
    for table in soup.find_all("table"):
        headers = [h.get_text(" ", strip=True).lower()
                   for h in table.find_all("th")]
        if "ride" not in headers or "usual at this hour" not in headers:
            continue
        ride_col = headers.index("ride")
        usual_col = headers.index("usual at this hour")
        rides = []
        for row in table.find_all("tr"):
            cells = row.find_all("td", recursive=False)
            if len(cells) <= max(ride_col, usual_col):
                continue
            name = cells[ride_col].get_text(" ", strip=True)
            value = cells[usual_col].get_text(" ", strip=True)
            match = re.fullmatch(r"(\d+)\s*min(?:ute)?s?", value, re.I)
            if name:
                rides.append((name, int(match.group(1)) if match else None))
        if rides:
            return rides
    raise ValueError("The Ride / Usual at this hour table is missing or empty.")


def read_usual_waittimes():
    response = requests.get(URL, timeout=20,
                            headers={"User-Agent": "USS-Course-Project/1.0"})
    response.raise_for_status()
    return parse_usual_waittimes(response.text)


def save_usual_waittimes(rides, collected_at=None):
    OUT.mkdir(exist_ok=True)
    path = OUT / "website_usual_waittimes.csv"
    now = (collected_at or datetime.now(SGT)).isoformat(timespec="seconds")
    # Collection time is not the timestamp of a live queue observation.
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["collected_at_sgt", "ride", "usual_wait_minutes", "data_type"])
        for name, minutes in rides:
            writer.writerow([now, name, minutes, "historical_hourly_average"])
    return path


def load_forecast_model():
    # Reuse the previous historical profiles and selected rho, not the noise bank.
    if MODEL.exists():
        with np.load(MODEL) as data:
            return data["base"], float(data["rho"])
    _, _, days, arr, a, _ = load()
    base = fit_profiles(arr[:a], days[:a])
    rho = 0.85  # Previously selected on the historical validation set.
    OUT.mkdir(exist_ok=True)
    np.savez(MODEL, base=base, rho=rho)
    return base, rho



def read_reference_snapshot(path):
    """Read ONE saved website reference snapshot, not a historical queue replay."""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("The website reference snapshot is empty.")
    if any(row["data_type"] != "historical_hourly_average" for row in rows):
        raise ValueError("Only website historical hourly averages are supported here.")
    timestamps = {row["collected_at_sgt"] for row in rows}
    if len(timestamps) != 1:
        raise ValueError("A comparison needs exactly one website snapshot.")
    stamp = datetime.fromisoformat(timestamps.pop())
    if stamp.tzinfo is None:
        raise ValueError("Snapshot timestamp must include a timezone.")
    rides = []
    for row in rows:
        text = row["usual_wait_minutes"].strip()
        value = int(text) if text else None
        if value is not None and value < 0:
            raise ValueError("Negative website waiting time.")
        rides.append((row["ride"], value))
    return rides, stamp.astimezone(SGT)


def normalize_ride(name):
    return " ".join(name.replace("™", "").replace("®", "")
                    .replace("’", "'").lower().split())


def reference_curve(base, ride_names, rides, collected_at, day_category=None):
    """Use website typical values for its current hour, CSV profiles otherwise.

    This is a reference-based estimate, NOT live dynamic correction. There is
    no actual observed residual, and the WAIT/Closed column is not read.
    """
    stamp = collected_at.astimezone(SGT)
    day = day_code(stamp.date()) if day_category is None else day_category
    if not 0 <= day < 8:
        raise ValueError("Day category must be 0–7.")
    now = stamp.hour * 60 + stamp.minute
    if not 600 <= now < 1200:
        raise ValueError("Reference snapshot is outside 10:00–20:00.")
    points = base[day].copy()
    website = {normalize_ride(name): value for name, value in rides}
    hour = stamp.hour * 60
    slots = (SLOTS >= hour) & (SLOTS < hour + 60)
    matched, missing = [], []
    for i, name in enumerate(ride_names):
        value = website.get(normalize_ride(name))
        if value is None:
            missing.append(name)
        else:
            points[i, slots] = value
            matched.append(name)
    if not matched:
        raise ValueError("No project attractions matched the website data.")
    return minute_curve(points), day, matched, missing


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch", action="store_true",
                        help="Refresh hourly reference values every 30 minutes.")
    args = parser.parse_args()
    while True:
        try:
            rides = read_usual_waittimes()
            print("Website historical hourly averages (not live waits):")
            for name, minutes in rides:
                print(f"{name}: {minutes} min" if minutes is not None
                      else f"{name}: Unavailable")
            print("Saved:", save_usual_waittimes(rides))
        except (requests.RequestException, ValueError, OSError) as error:
            print("Website reference data unavailable:", error)
            if not args.watch:
                raise SystemExit(1)
        if not args.watch:
            break
        time.sleep(30 * 60)
