# Universal Studios Singapore Route Planner — Final Web & SA + MLP

This directory contains the final route planning engine (`SA + MLP`), updated Full/Relaxed route rules (`rules/route_rules.py`, `rules/route_cost.py`), Flask API (`app.py`), and responsive web interface (`web/`) with an illustrated low-opacity Universal Studios Singapore park background.

## Quick Start

```powershell
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 in a desktop or mobile browser.

Run automated tests:

```powershell
python -m unittest discover -s tests -v
```

## Zone-aware routing

SA + MLP still checks required attractions, show windows and the visit budget. Every fifth
iteration can regroup the stops of a zone split across the itinerary. At the end, the
planner keeps the highest feasible stop count found and considers routes within 20 minutes
of the best cost found for that count. Full Mode uses total visiting time. Relaxed Mode
uses waiting plus walking time. Within that window, the planner prefers fewer zone
re-entries, then fewer walking minutes, then a lower mode cost.

The route response's `zoneReentries` field counts returns to an earlier zone after
visiting another zone. Sitting through a show or walking through a zone without making
a stop there does not add a return on its own.

## Reproduce the ablation

Run `python -m validation.ablation_study` to summarize the bundled website-reference comparison. The summary records its source in `output/sa_ablation.csv`.

For a fresh comparison using held-out historical observations, run `python -m validation.algorithm_comparison` first, then rerun the ablation. These commands replace the local comparison and ablation outputs. The web app continues to use its bundled guidance model.

## Key Features (Aligned with Final Rules & Validation)

- **Automatic Visit-Date Classification**: Users select a visit date (defaulting to today in SGT); the backend automatically determines `Weekday`, `Weekend`, or Singapore `Public Holiday` for supported dates from 2023 through 2027 (`GET /api/v1/day-type`).
- **Fixed Best Algorithm (`SA + MLP`)**: Directly runs `algorithms/sa_mlp.py` with `output/guidance_models.pkl` — no algorithm dropdown required.
- **4-Step Guided Flow**: Step 1 Visit Date & Time → Step 2 Must-Play Attractions & Shows → Step 3 Full Mode / Relaxed Mode → Step 4 Recommended Route & Map.
- **Mode-Aligned Result Indicators** (strictly computed by the backend):
  - **Full Mode**: Primary indicators are **Total Number of Attractions** and **Total Visiting Time**.
  - **Relaxed Mode**: Primary indicators are **Total Number of Attractions** and **Total Waiting and Walking Time** (with >= 15 min scheduled rest breaks and optional wait <= 20 min).
  - Supplementary details include required vs. additional attractions, total waiting/walking/experience/rest time, estimated finish time, and remaining available time.
- **Illustrated USS Park Background Map**: Low-opacity cartographic USS lagoon & 6-zone base map overlaid with collision-free attraction/show cards, clear visit-order arrows, and bidirectional timeline synchronization.
