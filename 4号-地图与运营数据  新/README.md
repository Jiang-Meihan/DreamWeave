# Member 4 — USS Map and Operational Data (Three Day Types + Ride Closure)

## Run

Python 3.10+; no third-party dependencies for supported holiday years (2023–2027).

```powershell
python uss_park_map.py --check-history --operations output --export output/park_map.json
```

This bundle uses the user's cleaned history (152,621 observations) under the original expected filename. No missing dates or slots are filled. Keep the original full history separately. All 14 rides, 3 shows, 1 gate and 289 directed pairwise walking connections are unchanged. The user-supplied eight-column show walking CSV is unchanged.

- `output/weekday.json`, `weekend.json`, `public_holiday.json`: calendar-selected historical profiles.
- `output/ride_closure.json`: weekday-based simulated all-day TRANSFORMERS closure; explicitly opt in with `scenario="ride_closure"` in `solve_historical` on a weekday date. No actual closure is claimed.
- `DATA_DICTIONARY.md`: full field, ID and source dictionary.
- `INTEGRATION_GUIDE.md`: Python interfaces, request/response, migration and member-specific integration.
- `test_ride_closure.py`, `closure_test_results.txt`: focused regression tests and actual run against original Member 2 search package. Member 2 package is not copied here.

Experimental opening 10:00–20:00; ride queue admission [10:00,19:30); show arrival at least 10 minutes before start. No crowd prediction or return-to-gate edge. Shows replay the 2026-11-24 snapshot; no real-time availability claims. Historical wait means default to positive observations, with zeros retained in data and sensitivity statistics. Do not use the old undirected Dijkstra loader.
