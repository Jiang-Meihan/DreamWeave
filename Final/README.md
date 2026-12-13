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

## Key Features (Aligned with Final Rules & Validation)

- **Automatic Visit-Date Classification**: Users select a visit date (defaulting to today in SGT); the backend automatically determines `Weekday`, `Weekend`, or Singapore `Public Holiday` (`GET /api/v1/day-type`).
- **Fixed Best Algorithm (`SA + MLP`)**: Directly runs `algorithms/sa_mlp.py` with `output/guidance_models.pkl` — no algorithm dropdown required.
- **4-Step Guided Flow**: Step 1 Visit Date & Time → Step 2 Must-Play Attractions & Shows → Step 3 Full Mode / Relaxed Mode → Step 4 Recommended Route & Map.
- **Mode-Aligned Result Indicators** (strictly computed by the backend):
  - **Full Mode**: Primary indicators are **Total Number of Attractions** and **Total Visiting Time**.
  - **Relaxed Mode**: Primary indicators are **Total Number of Attractions** and **Total Waiting and Walking Time** (with >= 15 min scheduled rest breaks and optional wait <= 20 min).
  - Supplementary details include required vs. additional attractions, total waiting/walking/experience/rest time, estimated finish time, and remaining available time.
- **Illustrated USS Park Background Map**: Low-opacity cartographic USS lagoon & 6-zone base map overlaid with collision-free attraction/show cards, clear visit-order arrows, and bidirectional timeline synchronization.
