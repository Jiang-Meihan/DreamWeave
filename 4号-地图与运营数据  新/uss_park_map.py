"""DreamWeave Member 4: USS map, 14 source attractions + 3 scheduled shows + gate.
Python 3.10+, standard library only (Member 2 adapter uses local parkroute).
Place the original CSV/JSON files in data/ next to this module.
Historical rides: StatSmith 2023–2024. Shows: ThemeParks.wiki 2026-11-24
snapshot; mixed dates are an experimental scenario, not an actual historical day.
New show walking costs are estimates from the user's supplied CSV, not road measurements.
Shows require arrival at least 10 minutes before the start; no assumed attendance.
Use the directed point-to-point matrix, not the legacy undirected Dijkstra loader.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import csv
import json
import math
import re
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from collections import Counter, defaultdict
from contextlib import nullcontext
from dataclasses import dataclass

DATA_DIR = Path(__file__).resolve().parent / "data"
ENTRANCE_ID = "entrance_main"
SOURCE_URL = "https://github.com/tristontan/StatSmith"

# ID, English name, Chinese name, zone, IP, theatre flag.
# These labels are for the project; they are not numeric source data.
ATTRACTIONS = (('revenge_of_the_mummy', 'Revenge of the Mummy', '木乃伊复仇', 'ancient_egypt', 'mummy', False),
 ('battlestar_human', 'Battlestar Galactica: HUMAN', '太空堡垒：人类', 'sci_fi_city', 'battlestar_galactica', False),
 ('battlestar_cylon',
  'Battlestar Galactica: CYLON',
  '太空堡垒：机械战士',
  'sci_fi_city',
  'battlestar_galactica',
  False),
 ('accelerator', 'Accelerator', '旋转加速器', 'sci_fi_city', 'sci_fi', False),
 ('transformers',
  'TRANSFORMERS The Ride: The Ultimate 3D Battle',
  '变形金刚3D对决',
  'sci_fi_city',
  'transformers',
  False),
 ('canopy_flyer', 'Canopy Flyer', '天幕飞行', 'lost_world', 'jurassic_park', False),
 ('dino_soarin', 'Dino-Soarin', '恐龙飞行', 'lost_world', 'jurassic_park', False),
 ('jurassic_park_rapids', 'Jurassic Park Rapids Adventure', '侏罗纪河流探险', 'lost_world', 'jurassic_park', False),
 ('shrek_4d', 'Shrek 4-D Adventure', '史瑞克4D影院', 'far_far_away', 'shrek', True),
 ('enchanted_airways', 'Enchanted Airways', '魔法飞行', 'far_far_away', 'shrek', False),
 ('puss_in_boots', "Puss In Boots' Giant Journey", '穿靴子的猫历险记', 'far_far_away', 'puss_in_boots', False),
 ('magic_potion_spin', 'Magic Potion Spin', '魔法药水旋转', 'far_far_away', 'shrek', False),
 ('treasure_hunters', 'Treasure Hunters', '寻宝奇兵', 'ancient_egypt', 'mummy', False),
 ('lights_camera_action',
  'Lights, Camera, Action! Hosted by Steven Spielberg',
  '电影特效体验',
  'new_york',
  'film',
  True))

ZONES = {'sci_fi_city': ('Sci-Fi City', '科幻城市'),
 'ancient_egypt': ('Ancient Egypt', '古埃及'),
 'lost_world': ('The Lost World', '失落世界'),
 'far_far_away': ('Far Far Away', '遥远王国'),
 'new_york': ('New York', '纽约')}

IPS = {'mummy': ('The Mummy / Ancient Egypt', '木乃伊与古埃及'),
 'battlestar_galactica': ('Battlestar Galactica', '太空堡垒'),
 'sci_fi': ('Sci-Fi', '科幻'),
 'transformers': ('TRANSFORMERS', '变形金刚'),
 'jurassic_park': ('Jurassic Park', '侏罗纪公园'),
 'shrek': ('Shrek', '史瑞克'),
 'puss_in_boots': ('Puss in Boots', '穿靴子的猫'),
 'film': ('Film', '电影')}

# Different CSVs use slightly different spellings for the same facility.
def _normalize(name):
    return " ".join(name.strip().replace("’", "'").casefold().split())


NAME_TO_ID = {_normalize(item[1]): item[0] for item in ATTRACTIONS}
NAME_TO_ID.update({
    _normalize("Shrek 4D"): "shrek_4d",
    _normalize("Lights, Camera, Action!"): "lights_camera_action",
    _normalize("Entrance"): ENTRANCE_ID,
})
WAIT_NAME_TO_ID = {item[1].replace("Puss In Boots'", "Puss In Boots’"): item[0]
                   for item in ATTRACTIONS}


# Fixed project scope; names and UUIDs must match both JSON source files.
SHOWS = {
    "waterworld": ("980ecb1a-e0ee-475d-91a5-487c9a550927", "水世界", "lost_world", "waterworld", 20, 3500),
    "trolls": ("74626398-1bc1-46c0-ab7f-cbfd3addc89f", "魔发精灵音乐剧", "hollywood", "trolls", 25, 1500),
    "donkey_live": ("e5bd8752-b340-4b58-8da5-08b9554f04fa", "驴子互动剧场", "far_far_away", "shrek", 15, None),
}
SHOW_ARRIVAL_BUFFER = 10  # minutes; arrival exactly 10 min early is allowed
SHOW_WALK_FILE = "uss_show_walktime.csv"  # rename the user's (2).csv to this
SHOW_DURATION_SOURCES = {
    "waterworld": "https://thebettervacation.com/singapore/best-live-shows-at-universal-studios-singapore/",
    "trolls": "https://www.straitstimes.com/singapore/parenting-education/fun-with-kids-fright-free-halloween-new-trolls-musical-at-universal-studios-book-donation-drive",
    "donkey_live": "https://www.thrillspace.com/entities/donkey-live",
}
CAPACITY_SOURCE = "https://www.rwsentosa.com/en/guide-to-fun/singapore-event-venues-mice-guide-resorts-world-sentosa"
SGT = timezone(timedelta(hours=8))
ZONES["hollywood"] = ("Hollywood", "好莱坞")
IPS.update({"waterworld": ("WaterWorld", "水世界"), "trolls": ("Trolls", "魔发精灵")})
NAME_TO_ID.update({_normalize("WaterWorld™"): "waterworld",
                   _normalize("WaterWorld"): "waterworld",
                   _normalize("Trolls Hug Time Jubilee!"): "trolls",
                   _normalize("Donkey LIVE"): "donkey_live"})


def show_ids():
    return list(SHOWS)


def visitable_ids(include_shows=True):
    """14 original attractions plus 3 scheduled shows; not the gate."""
    return attraction_ids(include_shows) + show_ids()


def _read_json(data_dir, filename):
    return json.loads((Path(data_dir) / filename).read_text(encoding="utf-8-sig"))


def _hm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def load_show_data(data_dir=DATA_DIR):
    """Read the two original JSON snapshots; fixed durations/capacities are assumptions.
    Store snapshot CLOSED status as metadata; use recorded planned times in simulation.
    """
    entities = _read_json(data_dir, "uss_entities.json")
    live = _read_json(data_dir, "uss_live_data.json")
    park_id = "f95d7f76-2024-4510-b799-26e122d0e448"
    if any(d.get("id") != park_id or d.get("timezone") != "Asia/Singapore"
           for d in (entities, live)):
        raise ValueError("JSON files must describe Universal Studios Singapore in Asia/Singapore")
    by_entity = {r["id"]: r for r in entities["children"]}
    by_live = {r["id"]: r for r in live["liveData"]}
    out = {}
    for sid, (uuid, zh, zone, ip, duration, capacity) in SHOWS.items():
        entity, record = by_entity[uuid], by_live[uuid]
        if any(r.get("entityType") != "SHOW" for r in (entity, record)):
            raise ValueError(f"Expected SHOW: {sid}")
        lat, lon = float(entity["location"]["latitude"]), float(entity["location"]["longitude"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError(f"Invalid coordinates: {sid}")
        sessions = []
        seen = set()
        for t in record.get("showtimes", []):
            dt = datetime.fromisoformat(t["startTime"])
            if dt.tzinfo is None:
                raise ValueError(f"Missing time zone: {sid}")
            dt = dt.astimezone(SGT)
            if dt.second or dt.microsecond:
                raise ValueError(f"Expected whole-minute showtime: {sid}")
            if dt in seen:
                raise ValueError(f"Duplicate showtime: {sid} {dt}")
            seen.add(dt)
            start = dt.hour * 60 + dt.minute
            if start < SHOW_ARRIVAL_BUFFER or start + duration > 1440:
                raise ValueError(f"Unsupported overnight show: {sid}")
            sessions.append({"date": dt.date().isoformat(), "startMinute": start,
                             "latestArrivalMinute": start - SHOW_ARRIVAL_BUFFER,
                             "endMinute": start + duration,
                             "startTime": _hm(start), "latestArrivalTime": _hm(start - SHOW_ARRIVAL_BUFFER),
                             "endTime": _hm(start + duration), "sourceStartTime": t["startTime"],
                             "sourceEndTime": t.get("endTime")})
        if not sessions:
            raise ValueError(f"No recorded showtimes: {sid}")
        sessions.sort(key=lambda x: (x["date"], x["startMinute"]))
        out[sid] = {"nodeId": sid, "nameEn": entity["name"], "nameZh": zh,
                    "entityId": uuid, "nodeType": "SHOW", "zoneId": zone, "ipId": ip,
                    "latitude": lat, "longitude": lon, "rideDurationMinutes": duration,
                    "showDurationMinutes": duration, "arrivalBufferMinutes": SHOW_ARRIVAL_BUFFER,
                    "capacity": capacity, "capacityLimited": capacity is not None,
                    "actualAttendance": None, "snapshotStatus": record["status"],
                    "lastUpdated": record.get("lastUpdated"), "showtimes": sessions,
                    "durationSource": SHOW_DURATION_SOURCES[sid],
                    "capacitySource": CAPACITY_SOURCE if capacity is not None else "user assumption: no capacity limit",
                    "scheduleSource": "uss_live_data.json", "coordinateSource": "uss_entities.json"}
    return out


def load_show_walktimes(data_dir=DATA_DIR):
    """Use exactly the user-supplied eight-column CSV. Never refit or replace its weights."""
    # Accept the uploaded filename as well, but never choose silently between two copies.
    base = Path(data_dir)
    alternate = "uss_show_walktime(2).csv"
    candidates = [name for name in (SHOW_WALK_FILE, alternate) if (base / name).is_file()]
    if len(candidates) != 1:
        raise ValueError("Keep exactly one show-walk CSV: uss_show_walktime.csv (renamed from (2)) or uss_show_walktime(2).csv")
    filename = candidates[0]
    fields = ("Origin Name", "Destination Name", "Duration", "walktime", "Origin ID", "Destination ID", "Straight-line Distance (m)", "Estimated Time (min)")
    ids, shows = set(visitable_ids()), set(show_ids())
    expected = {(a, b) for a in ids | {ENTRANCE_ID} for b in ids
                if a != b and (a in shows or b in shows)}
    out = {}
    for row in _read_csv(data_dir, filename, fields):
        a, b = row["Origin ID"].strip(), row["Destination ID"].strip()
        if (a, b) not in expected:
            raise ValueError(f"Unexpected show-walk edge: {a} -> {b}")
        if NAME_TO_ID.get(_normalize(row["Origin Name"])) != a or NAME_TO_ID.get(_normalize(row["Destination Name"])) != b:
            raise ValueError(f"Name/ID mismatch: {a} -> {b}")
        w = int(row["walktime"])
        if w != _quantity(row["Duration"], "mins?"):
            raise ValueError(f"Conflicting walktime: {a} -> {b}")
        straight = row["Straight-line Distance (m)"].strip()
        straight = float(straight) if straight else None
        estimated = float(row["Estimated Time (min)"])
        if (straight is not None and (not math.isfinite(straight) or straight < 0)) or not math.isfinite(estimated):
            raise ValueError(f"Invalid estimate: {a} -> {b}")
        _insert(out, (a, b), {"walkingMinutes": w, "straightLineDistanceMeters": straight,
                             "estimatedTimeMinutes": estimated, "source": filename,
                             "dataType": "estimated"}, filename)
    if set(out) != expected:
        raise ValueError(f"Missing show-walk edges: {sorted(expected - set(out))}")
    return out


def next_show_visit(show, arrival_minute, *, schedule_date=None, deadline=1440,
                    party_size=1, attendance_by_start=None):
    """Return earliest feasible session (minutes since midnight), or None.
    Waiting includes the 10-minute buffer; never add it twice. Capacity is only
    enforced for known party size / explicitly supplied existing attendance.
    By default replay the single source date; for multi-day data pass schedule_date.
    """
    if type(arrival_minute) is not int or not 0 <= arrival_minute < 1440:
        raise ValueError("arrival_minute must be an integer from 0 to 1439")
    if type(party_size) is not int or party_size < 1:
        raise ValueError("party_size must be positive")
    dates = {s["date"] for s in show["showtimes"]}
    if schedule_date is None:
        if len(dates) != 1:
            raise ValueError("Select schedule_date for multi-day showtimes")
        schedule_date = next(iter(dates))
    capacity = show["capacity"]
    for session in sorted(show["showtimes"], key=lambda s: s["startMinute"]):
        if session["date"] != str(schedule_date) or arrival_minute > session["latestArrivalMinute"] or session["endMinute"] > deadline:
            continue
        start = session["startMinute"]
        attendance = (attendance_by_start or {}).get(start)
        if attendance is not None and (type(attendance) is not int or attendance < 0):
            raise ValueError("Known attendance must be a nonnegative integer")
        if capacity is not None and (party_size > capacity or (attendance is not None and attendance + party_size > capacity)):
            continue
        return {**session, "arrivalMinute": arrival_minute, "waitMinutes": start - arrival_minute,
                "showDurationMinutes": show["showDurationMinutes"], "departureMinute": session["endMinute"],
                "capacityChecked": capacity is not None and attendance is not None}
    return None


def get_show_durations(*, data_dir=DATA_DIR):
    return {a: s["showDurationMinutes"] for a, s in load_show_data(data_dir).items()}


def get_show_schedule(*, data_dir=DATA_DIR):
    return load_show_data(data_dir)


def attraction_ids(include_shows=True):
    """All 14 source attractions. The legacy argument cannot disable theatres."""
    if include_shows is not True:
        raise ValueError("This map always includes all 14 attractions; include_shows must be True.")
    return [item[0] for item in ATTRACTIONS]


def _read_csv(data_dir, filename, fields):
    path = Path(data_dir) / filename
    if not path.is_file():
        raise FileNotFoundError(f"Missing CSV: {path}. Copy the original file into the data folder.")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not set(fields).issubset(reader.fieldnames or []):
            raise ValueError(f"{filename}: expected columns {fields}; found {reader.fieldnames}")
        for row in reader:
            yield row


def _quantity(text, unit):
    # Source files store e.g. '94 m', '1 min', '7 mins'.
    match = re.fullmatch(r"\s*(\d+)\s*" + unit + r"\s*", text)
    if not match or int(match.group(1)) <= 0:
        raise ValueError(f"Invalid positive quantity: {text!r}")
    return int(match.group(1))


def _insert(table, key, value, source):
    if key in table:
        raise ValueError(f"{source}: duplicate record {key}")
    table[key] = value


def load_map_data(data_dir=DATA_DIR):
    """Read and validate original CSVs. Call once per map build, not per search step."""
    ids = set(attraction_ids(True))
    coordinates, distances, source_times, walk_times = {}, {}, {}, {}
    file1 = "attractions_distances.csv"
    fields1 = ("Origin Name", "Origin Coordinates", "Destination Name",
               "Destination Coordinates", "Distance", "Duration")
    for row in _read_csv(data_dir, file1, fields1):
        a = NAME_TO_ID.get(_normalize(row["Origin Name"]))
        b = NAME_TO_ID.get(_normalize(row["Destination Name"]))
        if a not in ids or b not in ids or a == b:
            continue
        for node, field in ((a, "Origin Coordinates"), (b, "Destination Coordinates")):
            lat, lon = map(float, row[field].split(","))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError(f"Invalid coordinates for {node}")
            if node in coordinates and coordinates[node] != (lat, lon):
                raise ValueError(f"Inconsistent coordinates for {node}")
            coordinates[node] = (lat, lon)
        _insert(distances, (a, b), _quantity(row["Distance"], "m"), file1)
        _insert(source_times, (a, b), _quantity(row["Duration"], "mins?"), file1)

    file2 = "uss_attractions_walktime.csv"
    fields2 = ("Origin Name", "Destination Name", "Duration", "walktime")
    for row in _read_csv(data_dir, file2, fields2):
        a = NAME_TO_ID.get(_normalize(row["Origin Name"]))
        b = NAME_TO_ID.get(_normalize(row["Destination Name"]))
        # Exclude restaurants and self-loops; preserve direction.
        if a not in ids | {ENTRANCE_ID} or b not in ids or a == b:
            continue
        minutes = int(row["walktime"])
        if minutes != _quantity(row["Duration"], "mins?"):
            raise ValueError(f"Conflicting Duration / walktime: {a} -> {b}")
        _insert(walk_times, (a, b), minutes, file2)

    pairs = {(a, b) for a in ids for b in ids if a != b}
    required = pairs | {(ENTRANCE_ID, b) for b in ids}
    for label, expected, actual in (("coordinates", ids, set(coordinates)),
                                    ("distances", pairs, set(distances)),
                                    ("source times", pairs, set(source_times)),
                                    ("walking times", required, set(walk_times))):
        missing = expected - actual
        if missing:
            raise ValueError(f"Missing {label}: {sorted(missing)}")
    for pair in pairs:
        if source_times[pair] != walk_times[pair]:
            raise ValueError(f"CSV time mismatch for {pair}: "
                             f"{source_times[pair]} vs {walk_times[pair]}")
    return coordinates, distances, walk_times


def _walking_matrix(walk_times, include_shows=True, entrance_override=None):
    ids = visitable_ids(include_shows)
    matrix = {a: {b: (0 if a == b else walk_times[a, b]) for b in ids}
              for a in [ENTRANCE_ID, *ids]}
    matrix[ENTRANCE_ID][ENTRANCE_ID] = 0
    for a, minutes in (entrance_override or {}).items():
        if a not in ids or type(minutes) is not int or minutes <= 0:
            raise ValueError(f"Invalid entrance override: {a}={minutes!r}")
        matrix[ENTRANCE_ID][a] = minutes
    return matrix


def walking_matrix(include_shows=True, entrance_override=None, *, data_dir=DATA_DIR):
    """Fresh point-to-point walking costs in minutes, no invented return to gate."""
    _, _, times = load_map_data(data_dir)
    times.update({p: v["walkingMinutes"] for p, v in load_show_walktimes(data_dir).items()})
    return _walking_matrix(times, include_shows, entrance_override)


def get_walking_minutes(origin, destination, include_shows=True,
                        entrance_override=None, *, data_dir=DATA_DIR):
    return walking_matrix(include_shows, entrance_override, data_dir=data_dir)[origin][destination]


def distance_matrix(include_shows=True, *, data_dir=DATA_DIR):
    """Original 14 facilities only: show straight-line distances are NOT route distances."""
    _, distances, _ = load_map_data(data_dir)
    ids = attraction_ids(include_shows)
    return {a: {b: (0 if a == b else distances[a, b]) for b in ids} for a in ids}


def load_ride_details(data_dir=DATA_DIR):
    """Read original ride details; retain exact seconds and conservative integer minutes.

    Additional Time is interpreted as seconds, as documented by the source project.
    Check the queue-time definition before including additional time in final experiments.
    """
    filename = "uss_ride_details.csv"
    details = {}
    for row in _read_csv(data_dir, filename, ("Ride", "Duration (s)", "Additional Time")):
        a = NAME_TO_ID.get(_normalize(row["Ride"]))
        if a not in attraction_ids(True):
            raise ValueError(f"{filename}: unknown ride name {row['Ride']!r}")
        try:
            ride = int(row["Duration (s)"])
            additional = int(row["Additional Time"])
        except (ValueError, TypeError) as exc:
            raise ValueError(f"{filename}: invalid duration for {a}") from exc
        if ride <= 0 or additional < 0:
            raise ValueError(f"{filename}: invalid duration for {a}")
        total = ride + additional
        _insert(details, a, {"rideDurationSeconds": ride,
                             "additionalTimeSeconds": additional,
                             "totalDurationSeconds": total,
                             "rideDurationMinutes": math.ceil(total / 60)}, filename)
    missing = set(attraction_ids(True)) - details.keys()
    if missing:
        raise ValueError(f"{filename}: missing ride details: {sorted(missing)}")
    return details


def get_ride_durations(include_shows=True, *, data_dir=DATA_DIR):
    """Return ride ID -> integer minutes, directly from the original CSV."""
    details = load_ride_details(data_dir)
    return {a: details[a]["rideDurationMinutes"] for a in attraction_ids(include_shows)}


def _validated_durations(ride_durations, ids, require_all=False):
    durations = dict(ride_durations or {})
    for a, value in durations.items():
        if a not in attraction_ids(True) or type(value) is not int or value < 1:
            raise ValueError(f"Invalid ride duration: {a}={value!r}")
    if require_all and set(ids) - durations.keys():
        raise ValueError("Missing ride durations: " + ", ".join(sorted(set(ids) - durations.keys())))
    return durations


def _build(include_shows, ride_durations, entrance_override, data_dir):
    ids = attraction_ids(include_shows)
    overrides = _validated_durations(ride_durations, ids)
    details = load_ride_details(data_dir)
    durations = {a: details[a]["rideDurationMinutes"] for a in ids}
    durations.update(overrides)
    coordinates, distances, times = load_map_data(data_dir)
    show_data = load_show_data(data_dir)
    show_edges = load_show_walktimes(data_dir)
    coordinates.update({a: (s["latitude"], s["longitude"]) for a, s in show_data.items()})
    times.update({p: v["walkingMinutes"] for p, v in show_edges.items()})
    matrix = _walking_matrix(times, include_shows, entrance_override)
    lats, lons = zip(*coordinates.values())
    nodes = [{"nodeId": ENTRANCE_ID, "nameEn": "Main Entrance", "nameZh": "主入口",
              "nodeType": "PUBLIC", "ipId": None, "zoneId": None,
              "rideDurationMinutes": 0, "x": None, "y": None,
              "latitude": None, "longitude": None}]
    for a, en, zh, zone, ip, show in ATTRACTIONS:
        if a not in ids:
            continue
        lat, lon = coordinates[a]
        nodes.append({"nodeId": a, "nameEn": en, "nameZh": zh,
                      "nodeType": "ATTRACTION", "ipId": ip, "zoneId": zone,
                      "rideDurationMinutes": durations[a], "isTheatre": show,
                      "openingTime": _hm(PARK_OPEN_MIN), "closingTime": _hm(PARK_CLOSE_MIN),
                      "queueCutoffTime": _hm(QUEUE_CUTOFF_MIN),
                      "rideDurationSeconds": details[a]["rideDurationSeconds"],
                      "additionalTimeSeconds": details[a]["additionalTimeSeconds"],
                      "totalDurationSeconds": details[a]["totalDurationSeconds"],
                      "rideDurationSource": "manual_override" if a in overrides else "uss_ride_details.csv",
                      "latitude": lat, "longitude": lon,
                      "x": round(0.05 + 0.9 * (lon-min(lons))/(max(lons)-min(lons)), 6),
                      "y": round(0.05 + 0.9 * (max(lats)-lat)/(max(lats)-min(lats)), 6)})
    for a, show in show_data.items():
        lat, lon = coordinates[a]
        nodes.append({**show,
                      "x": round(0.05 + 0.9 * (lon-min(lons))/(max(lons)-min(lons)), 6),
                      "y": round(0.05 + 0.9 * (max(lats)-lat)/(max(lats)-min(lats)), 6)})
    edges = [{"fromNodeId": a, "toNodeId": b, "walkingMinutes": w,
              "distanceMeters": distances.get((a, b)),
              "source": ("manual_entrance_override" if a == ENTRANCE_ID and b in (entrance_override or {})
                         else "uss_attractions_walktime.csv" if a == ENTRANCE_ID
                         else "uss_attractions_walktime.csv + attractions_distances.csv")}
             for a, row in matrix.items() for b, w in row.items() if a != b]
    for edge in edges:
        pair = (edge["fromNodeId"], edge["toNodeId"])
        if pair in show_edges:
            edge.update(show_edges[pair])
            edge["walkingMinutes"] = matrix[pair[0]][pair[1]]
            if pair[0] == ENTRANCE_ID and pair[1] in (entrance_override or {}):
                edge["source"] = "manual_entrance_override"
                edge["dataType"] = "manual_override"
    raw = {"schemaVersion": "1.5-uss-history-20-close", "parkId": "universal_studios_singapore",
           "graphType": "DIRECTED_WEIGHTED_PAIRWISE", "timeUnit": "minute",
           "coordinateSystem": "normalized_source_coordinates_north_up",
           "historicalPeriod": "2023-2024", "simulated": True,
           "showScheduleDates": sorted({t["date"] for s in show_data.values() for t in s["showtimes"]}),
           "showArrivalBufferMinutes": SHOW_ARRIVAL_BUFFER, "showCount": len(show_data),
           "parkOpenTime": _hm(PARK_OPEN_MIN), "parkCloseTime": _hm(PARK_CLOSE_MIN),
           "rideQueueCutoffTime": _hm(QUEUE_CUTOFF_MIN), "rideQueueCutoffBufferMinutes": QUEUE_CUTOFF_BUFFER,
           "walkingTimeSource": SOURCE_URL, "walkingTimeType": "source_route_estimate_and_show_regression_estimate",
           "rideDurationsComplete": all(a in durations for a in ids),
           "rideDurationPolicy": "ceil((Duration (s) + Additional Time in seconds) / 60); explicit overrides take precedence",
           "rideDurationSource": "uss_ride_details.csv",
           "nodes": nodes, "edges": edges,
           "ipCategories": [{"ipId": k, "nameEn": v[0], "nameZh": v[1]}
                            for k,v in IPS.items() if any(n["ipId"] == k for n in nodes)],
           "zones": [{"zoneId": k, "nameEn": v[0], "nameZh": v[1]}
                     for k,v in ZONES.items() if any(n["zoneId"] == k for n in nodes)],
           "notes": ["Point-to-point route estimates, not physical road edges.",
                     "Use original walking matrix, not legacy undirected Dijkstra.",
                     "No reverse entrance records or verified entrance coordinates.",
                     "Two original theatre attractions are ordinary visitable nodes; three new SHOW nodes have fixed sessions.",
                      "Show walking times come from the user-supplied CSV and are estimates.",
                      "Show sessions are planned times from a 2026 snapshot, not 2023–2024 observations; snapshot CLOSED does not establish all-day closure.",
                      "Actual show attendance is unknown; Donkey LIVE capacity is deliberately unrestricted.",
                     "Ride durations are source estimates; check additional-time overlap with queue time."]}
    return raw, matrix


def build_map(include_shows=True, ride_durations=None, entrance_override=None, *, data_dir=DATA_DIR):
    """Member 4-style map dictionary; read the CSVs on every call."""
    raw, _ = _build(include_shows, ride_durations, entrance_override, data_dir)
    return raw


def build_member2_inputs(ride_durations=None, include_shows=True, entrance_override=None, *, data_dir=DATA_DIR):
    """Return Member 2 MapData + matrix. SHOW is mapped to ATTRACTION for legacy candidate selection. Use ShowAwareOperations or solve_with_shows, never plain ride-only OpsData for shows."""
    from parkroute.data import Node, Edge, MapData
    raw, matrix = _build(include_shows, ride_durations, entrance_override, data_dir)
    nodes = {n["nodeId"]: Node(node_id=n["nodeId"], name_en=n["nameEn"],
                               node_type="ATTRACTION" if n["nodeType"] == "SHOW" else n["nodeType"], ip_id=n["ipId"],
                               ride_minutes=n["rideDurationMinutes"], x=n["x"], y=n["y"],
                               zone_id=n["zoneId"]) for n in raw["nodes"]}
    edges = [Edge(e["fromNodeId"], e["toNodeId"], e["walkingMinutes"]) for e in raw["edges"]]
    adjacency = {a: [(b, w) for b, w in row.items() if a != b] for a, row in matrix.items()}
    return MapData(nodes, edges, adjacency), matrix


def validate_history_names(data_dir=DATA_DIR):
    """Optional: check that all source wait-time facility names map to IDs."""
    filename = "uss_30min_interval_avg_waittimes.csv"
    names = {row["Ride"] for row in _read_csv(data_dir, filename, ("Ride", "Date Time", "Waittime"))}
    mapped = {NAME_TO_ID.get(_normalize(name)) for name in names}
    if mapped != set(attraction_ids(True)):
        raise ValueError(f"Historical names do not match the map: {sorted(names)}")
    return len(names)


def validate_map(include_shows=True, *, data_dir=DATA_DIR):
    raw, matrix = _build(include_shows, None, None, data_dir)
    ids = set(visitable_ids(include_shows))
    expected = {(a, b) for a in ids | {ENTRANCE_ID} for b in ids if a != b}
    actual = {(e["fromNodeId"], e["toNodeId"]): e["walkingMinutes"] for e in raw["edges"]}
    nodes = {n["nodeId"]: n for n in raw["nodes"]}
    if (set(actual) != expected or len(actual) != len(raw["edges"])
            or set(matrix) != ids | {ENTRANCE_ID} or set(nodes) != set(matrix)
            or len(nodes) != len(raw["nodes"])
            or any(matrix[a][b] != w for (a,b), w in actual.items())):
        raise ValueError("Map validation failed")
    counts = {kind: sum(n["nodeType"] == kind for n in raw["nodes"]) for kind in ("ATTRACTION", "SHOW", "PUBLIC")}
    if counts != {"ATTRACTION": 14, "SHOW": 3, "PUBLIC": 1}:
        raise ValueError(f"Invalid node counts: {counts}")
    return {"nodes": len(nodes), "attractions": counts["ATTRACTION"], "shows": counts["SHOW"],
            "entrances": counts["PUBLIC"], "directedLinks": len(actual)}


class ShowAwareOperations:
    """Adapter for the original Member 2 OpsData API; no changes to search.py.
    Explicitly replays a selected show schedule date on the experimental visit day.
    Unknown attendance is NOT measured zero: legacy crowd=0 is a neutral placeholder,
    and mixed-show LOWEST_CROWD results must not be interpreted as actual crowd ranking.
    """
    def __init__(self, ride_ops, *, schedule_date=None, data_dir=DATA_DIR,
                 party_size=1, attendance=None):
        self.ride_ops = ride_ops
        self.shows = load_show_data(data_dir)
        dates = {t["date"] for s in self.shows.values() for t in s["showtimes"]}
        if schedule_date is None and len(dates) != 1:
            raise ValueError("Select an explicit schedule_date")
        self.schedule_date = str(schedule_date) if schedule_date is not None else next(iter(dates))
        if self.schedule_date not in dates:
            raise ValueError("Requested show schedule date is absent from the source JSON")
        if type(party_size) is not int or party_size < 1:
            raise ValueError("party_size must be positive")
        self.party_size = party_size
        self.attendance = attendance or {}
        self.simulated = True
        self.open_min, self.close_min = PARK_OPEN_MIN, PARK_CLOSE_MIN
        if (ride_ops.open_min, ride_ops.close_min) != (self.open_min, self.close_min):
            raise ValueError("Ride operations must use 10:00–20:00")
        self.updated_at = ride_ops.updated_at

    def __getattr__(self, name):
        return getattr(self.ride_ops, name)

    def _visit(self, a, arrival, deadline=None):
        return next_show_visit(self.shows[a], arrival, schedule_date=self.schedule_date,
                               deadline=min(self.close_min, deadline if deadline is not None else self.close_min),
                               party_size=self.party_size, attendance_by_start=self.attendance.get(a))

    def at(self, attraction_id, clock):
        if attraction_id not in self.shows:
            if not can_join_ride_queue(clock):
                return QueueOperation("CLOSED", 0)
            return self.ride_ops.at(attraction_id, clock)
        if not self.open_min <= clock < self.close_min:
            return None
        visit = self._visit(attraction_id, clock)
        if visit is None:
            return QueueOperation("CLOSED", 0)
        return QueueOperation("OPEN", visit["waitMinutes"])

    def min_wait(self, attraction_id):
        if attraction_id not in self.shows:
            return self.ride_ops.min_wait(attraction_id)
        return SHOW_ARRIVAL_BUFFER

    def open_in_window(self, attraction_id, start, end):
        if attraction_id not in self.shows:
            return start < min(end, QUEUE_CUTOFF_MIN) and self.ride_ops.open_in_window(attraction_id, start, min(end, QUEUE_CUTOFF_MIN))
        arrival = max(start, self.open_min)
        return arrival < min(end, self.close_min) and self._visit(attraction_id, arrival, end) is not None

    def closed_all_day(self, attraction_id):
        if attraction_id not in self.shows:
            return not self.open_in_window(attraction_id, self.open_min, self.close_min)
        return not self.open_in_window(attraction_id, self.open_min, self.close_min)


def solve_with_shows(request, ride_ops, *, data_dir=DATA_DIR, schedule_date=None,
                     party_size=1, attendance=None, beam_width=200, pruning=False, with_stats=False):
    """Use original Member 2 solve() with scheduled shows and direct source matrix.
    Default pruning off: original lower bound needs review for non-metric pairwise times.
    """
    from parkroute.service import solve
    map_data, matrix = build_member2_inputs(data_dir=data_dir)
    ops = ShowAwareOperations(ride_ops, schedule_date=schedule_date, data_dir=data_dir,
                              party_size=party_size, attendance=attendance)
    response = solve(request, map_data, ops, matrix=matrix, beam_width=beam_width,
                     pruning=pruning, with_stats=with_stats)
    response["showScheduleDate"] = ops.schedule_date
    response["showAttendanceKnown"] = False  # no observed attendance in source data
    response["routes"] = [r for r in response["routes"] if r["strategy"] != "LOWEST_CROWD"]
    response["crowdEnabled"] = False
    return response


# ---- Historical waiting times and experimental operating hours ----
PARK_OPEN_MIN = 10 * 60
PARK_CLOSE_MIN = 20 * 60
QUEUE_CUTOFF_BUFFER = 30
QUEUE_CUTOFF_MIN = PARK_CLOSE_MIN - QUEUE_CUTOFF_BUFFER
HISTORY_FILE = 'uss_30min_interval_avg_waittimes.csv'
SLOT_MINUTES = 30
DAY_TYPES = ("weekday", "weekend", "public_holiday")
DEFAULT_CLOSED_RIDES = ("transformers",)

# Singapore MOM gazetted holidays, including observed days and polling days.
# Historical calendar is fixed for reproducibility; no holiday CSV needed.
# Sources: https://www.mom.gov.sg/newsroom/press-releases/2022/0408-public-holidays-for-2023
# https://www.mom.gov.sg/newsroom/press-releases/2022/0929-revised-date-for-vesak-day-2023
# https://www.mom.gov.sg/newsroom/press-releases/2023/0822-public-holiday-on-polling-day---1-sep-2023
# https://www.mom.gov.sg/newsroom/press-releases/2023/0524-public-holidays-for-2024
# https://www.mom.gov.sg/newsroom/press-releases/2024/0805-public-holidays-for-2025
# https://www.mom.gov.sg/newsroom/press-releases/2025/0616-public-holidays-for-2026
# https://www.mom.gov.sg/newsroom/press-releases/2026/0618-public-holidays-for-2027
_HOLIDAYS = {
    2023: '01-01 01-02 01-22 01-23 01-24 04-07 04-22 05-01 06-02 06-29 08-09 09-01 11-12 11-13 12-25',
    2024: '01-01 02-10 02-11 02-12 03-29 04-10 05-01 05-22 06-17 08-09 10-31 12-25',
    2025: '01-01 01-29 01-30 03-31 04-18 05-01 05-03 05-12 06-07 08-09 10-20 12-25',
    2026: '01-01 02-17 02-18 03-21 04-03 05-01 05-27 05-31 06-01 08-09 08-10 11-08 11-09 12-25',
    2027: '01-01 02-06 02-07 02-08 03-10 03-26 05-01 05-17 05-20 08-09 10-28 12-25',
}


def classify_day(visit_date):
    """Classify as weekday, weekend or public_holiday; holiday takes precedence."""
    day = date.fromisoformat(visit_date) if isinstance(visit_date, str) else visit_date
    if not isinstance(day, date) or isinstance(day, datetime):
        raise TypeError('Expected a date or YYYY-MM-DD')
    if day.year in _HOLIDAYS:
        holiday = day.strftime('%m-%d') in _HOLIDAYS[day.year].split()
    else:
        try:
            import holidays
        except ImportError as exc:
            raise ValueError('For years outside 2023–2027 install holidays: python -m pip install -U holidays; verify that the year is supported.') from exc
        calendar = holidays.country_holidays('SG', years=[day.year])
        if not calendar:
            raise ValueError(f'No Singapore holiday calendar for {day.year}')
        holiday = day in calendar
    # Public holidays take precedence, including those falling on weekends.
    if holiday:
        return "public_holiday"
    if day.weekday() >= 5:
        return "weekend"
    return "weekday"


def can_join_ride_queue(arrival_minute):
    """19:30 itself is already closed for new queues."""
    return PARK_OPEN_MIN <= arrival_minute < QUEUE_CUTOFF_MIN


def build_wait_profiles(data_dir=DATA_DIR, *, include_zero=False, filtered_csv=None):
    """Aggregate source records by day type, ride, and half-hour timestamp.
    Raw timestamps have no offset; interpreted as Singapore local time.
    Default positive-only mean is conditional on observed positive waits, NOT proof
    of opening or a count of actual visitors. Zero-inclusive sensitivity is retained.
    19:30 and 20:00 observations are retained in statistics, not new-queue slots.
    """
    ids = attraction_ids()
    buckets = defaultdict(list)
    day_types = {}
    counts = Counter()
    dates = defaultdict(set)
    writer = None
    if filtered_csv is not None:
        output = Path(filtered_csv)
        if output.resolve() == (Path(data_dir) / HISTORY_FILE).resolve():
            raise ValueError('Do not overwrite the original history CSV')
        output.parent.mkdir(parents=True, exist_ok=True)
    with (Path(filtered_csv).open('w', encoding='utf-8-sig', newline='') if filtered_csv is not None else nullcontext(None)) as handle:
        if handle is not None:
            writer = csv.DictWriter(handle, fieldnames=['Ride','Date Time','Waittime'])
            writer.writeheader()
        for row in _read_csv(data_dir, HISTORY_FILE, ('Ride','Date Time','Waittime')):
            counts['sourceRows'] += 1
            a = NAME_TO_ID.get(_normalize(row['Ride']))
            if a not in ids:
                raise ValueError(f"Unknown history ride: {row['Ride']}")
            dt = datetime.fromisoformat(row['Date Time'])
            if dt.tzinfo is not None:
                dt = dt.astimezone(SGT)
            minute = dt.hour * 60 + dt.minute
            if dt.second or dt.microsecond or minute % SLOT_MINUTES:
                raise ValueError(f'Unexpected timestamp: {dt}')
            if not PARK_OPEN_MIN <= minute <= PARK_CLOSE_MIN:
                continue
            wait = float(row['Waittime'])
            if not math.isfinite(wait) or wait < 0:
                raise ValueError(f'Invalid waiting time: {row}')
            day = dt.date()
            if day not in day_types:
                day_types[day] = classify_day(day)
            kind = day_types[day]
            buckets[kind,a,minute].append(wait)
            counts['retainedRows'] += 1
            counts[kind] += 1
            counts['zeroRows' if wait == 0 else 'positiveRows'] += 1
            dates[kind].add(day)
            if writer is not None:
                writer.writerow(row)
    profiles = {}
    for kind in DAY_TYPES:
        statistics = []
        slots = []
        for minute in range(PARK_OPEN_MIN, PARK_CLOSE_MIN + 1, SLOT_MINUTES):
            operations = []
            for a in ids:
                values = buckets[kind,a,minute]
                positive = [v for v in values if v > 0]
                chosen = values if include_zero else positive
                avg = sum(chosen)/len(chosen) if chosen else None
                wait_minutes = math.ceil(avg) if avg is not None else None
                statistics.append({'attractionId': a, 'time': _hm(minute),
                    'sampleCount': len(values), 'positiveCount': len(positive),
                    'zeroCount': len(values)-len(positive),
                    'meanIncludingZero': round(sum(values)/len(values),4) if values else None,
                    'meanPositiveOnly': round(sum(positive)/len(positive),4) if positive else None,
                    'waitMinutes': wait_minutes})
                if minute < PARK_CLOSE_MIN:
                    is_open = can_join_ride_queue(minute) and wait_minutes is not None
                    operations.append({'attractionId': a, 'status': 'OPEN' if is_open else 'CLOSED',
                        'waitMinutes': wait_minutes if is_open else None,
                        'reason': 'historical_estimate' if is_open else ('queue_cutoff' if minute >= QUEUE_CUTOFF_MIN else 'no_usable_samples')})
            if minute < PARK_CLOSE_MIN:
                slots.append({'startTime': _hm(minute), 'endTime': _hm(minute + SLOT_MINUTES), 'attractions': operations})
        profiles[kind] = {'scenarioId': kind, 'simulated': True,
            'openTime': _hm(PARK_OPEN_MIN), 'closeTime': _hm(PARK_CLOSE_MIN),
            'queueCutoffTime': _hm(QUEUE_CUTOFF_MIN), 'queueCutoffBufferMinutes': QUEUE_CUTOFF_BUFFER,
            'historyTimeRangeInclusive': ['10:00','20:00'], 'slotMinutes': SLOT_MINUTES,
            'source': HISTORY_FILE, 'sourceRows': counts['sourceRows'],
            'retainedRows': counts[kind], 'historicalDateCount': len(dates[kind]),
            'zeroPolicy': 'include_zero' if include_zero else 'positive_only',
            'timestampPolicy': 'naive timestamps assumed Singapore local time',
            'waitRounding': 'ceil', 'crowdEnabled': False,
            'slots': slots, 'historicalStatistics': statistics}
    return profiles, dict(counts)


def build_ride_closure_profile(weekday_profile, closed_ride_ids=DEFAULT_CLOSED_RIDES):
    """Create a separate all-day simulated closure from the weekday profile.
    Preserve the historical statistics, other ride operations and map data.
    """
    if weekday_profile.get("scenarioId") != "weekday":
        raise ValueError("The closure scenario must be based on weekday")
    if isinstance(closed_ride_ids, str):
        raise TypeError("Pass a sequence of ride IDs, not a string")
    closed = sorted(set(closed_ride_ids))
    if not closed or not set(closed) <= set(attraction_ids()):
        raise ValueError("Closure IDs must be existing ordinary ride IDs")
    profile = deepcopy(weekday_profile)
    profile.update(scenarioId="ride_closure", baseScenarioId="weekday",
                   closedAttractionIds=closed, closureType="simulated_all_day",
                   simulated=True)
    for slot in profile["slots"]:
        for operation in slot["attractions"]:
            if operation["attractionId"] in closed:
                operation.update(status="CLOSED", waitMinutes=None,
                                 reason="simulated_ride_closure")
    return profile


def load_wait_profiles(output_dir):
    """Load the three generated historical templates once, for repeated requests."""
    return {kind: _read_json(output_dir, kind + ".json") for kind in DAY_TYPES}


@dataclass(frozen=True)
class QueueOperation:
    status: str
    wait: int
    crowd: int = 0  # legacy search API compatibility only; no crowd data/model


class HistoricalOperations:
    """Duck-compatible with Member 2 OpsData, without a crowd prediction model."""
    def __init__(self, profiles, visit_date, *, scenario=None,
                 closed_ride_ids=DEFAULT_CLOSED_RIDES):
        self.visit_date = str(visit_date)
        self.day_type = classify_day(visit_date)
        if self.day_type not in profiles:
            raise ValueError(f"Missing profile {self.day_type}; regenerate the three day profiles.")
        if scenario not in (None, "ride_closure"):
            raise ValueError("scenario must be None or ride_closure")
        if scenario == "ride_closure":
            if self.day_type != "weekday":
                raise ValueError("The weekday-based closure test requires a weekday visit date")
            self.profile = build_ride_closure_profile(profiles["weekday"], closed_ride_ids)
        else:
            self.profile = profiles[self.day_type]
        self.scenario_id = self.profile["scenarioId"]
        self.open_min, self.close_min = PARK_OPEN_MIN, PARK_CLOSE_MIN
        self.updated_at = None  # historical aggregate, no live update timestamp
        self.simulated = True
        self._slots = {}
        for s in self.profile['slots']:
            h,m = map(int,s['startTime'].split(':'))
            self._slots[h*60+m] = {a['attractionId']: QueueOperation(a['status'], a['waitMinutes'] or 0) for a in s['attractions']}

    def at(self, attraction_id, clock):
        if attraction_id not in attraction_ids():
            return None
        if not can_join_ride_queue(clock):
            return QueueOperation('CLOSED',0)
        return self._slots.get(clock // SLOT_MINUTES * SLOT_MINUTES, {}).get(attraction_id)

    def min_wait(self, attraction_id):
        return min((s[attraction_id].wait for s in self._slots.values() if attraction_id in s and s[attraction_id].status == 'OPEN'), default=0)

    def open_in_window(self, attraction_id, start, end):
        return any(self.at(attraction_id, t) is not None and self.at(attraction_id,t).status == 'OPEN'
                   for t in range(max(start,self.open_min), min(end,QUEUE_CUTOFF_MIN)))

    def closed_all_day(self, attraction_id):
        return not self.open_in_window(attraction_id,self.open_min,self.close_min)


def solve_historical(request, *, profiles=None, data_dir=DATA_DIR, include_zero=False,
                     scenario=None, closed_ride_ids=DEFAULT_CLOSED_RIDES, **kwargs):
    """Automatically select the scenario using the requested entry date (Singapore time)."""
    dt = datetime.fromisoformat(request['entryTime'])
    if dt.tzinfo is None:
        raise ValueError('entryTime must include timezone offset')
    if profiles is None:
        profiles, _ = build_wait_profiles(data_dir, include_zero=include_zero)
    ops = HistoricalOperations(profiles, dt.astimezone(SGT).date(),
                               scenario=scenario, closed_ride_ids=closed_ride_ids)
    result = solve_with_shows(request, ops, data_dir=data_dir, **kwargs)
    result['dayType'] = ops.day_type
    result['scenarioId'] = ops.scenario_id
    result['closedAttractionIds'] = ops.profile.get('closedAttractionIds', [])
    result['queueCutoffTime'] = _hm(QUEUE_CUTOFF_MIN)
    result['crowdEnabled'] = False
    return result



def main():
    parser = argparse.ArgumentParser(description="Load USS map with 14 attractions and 3 scheduled shows")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--include-shows", action="store_true", default=True,
                        help="Legacy flag; all 14 attractions and 3 scheduled shows are always included.")
    parser.add_argument("--check-history", action="store_true")
    parser.add_argument("--export", type=Path, help="Optional map JSON export")
    parser.add_argument("--durations", type=Path, help="Optional manual overrides: JSON object of ride IDs -> positive integer minutes")
    parser.add_argument("--operations", type=Path, help="Export filtered history and three day profiles to this folder")
    parser.add_argument("--visit-date", help="YYYY-MM-DD: automatically select and print day type")
    parser.add_argument("--include-zero", action="store_true", help="Sensitivity analysis: include zero waits in means")
    args = parser.parse_args()
    durations = json.loads(args.durations.read_text(encoding="utf-8")) if args.durations else None
    raw, matrix = _build(args.include_shows, durations, None, args.data_dir)
    print("Data directory:", args.data_dir.resolve())
    print("Validation:", validate_map(args.include_shows, data_dir=args.data_dir))
    print(f"{'Facility ID':25s} {'Gate walk (min)':>15s} {'Ride (s)':>9s} {'Extra (s)':>10s} {'Total (s)':>10s} {'Ride (min)':>11s}")
    for n in raw["nodes"]:
        a = n["nodeId"]
        if n["nodeType"] != "ATTRACTION":
            continue
        print(f"{a:25s} {matrix[ENTRANCE_ID][a]:15d} {n['rideDurationSeconds']:9d} "
              f"{n['additionalTimeSeconds']:10d} {n['totalDurationSeconds']:10d} {n['rideDurationMinutes']:11d}")
    print("\nScheduled shows (source snapshot; 10 min early arrival required):")
    for n in raw["nodes"]:
        if n["nodeType"] != "SHOW":
            continue
        capacity = n["capacity"] if n["capacity"] is not None else "unlimited (model assumption)"
        print(f"{n['nodeId']}: gate={matrix[ENTRANCE_ID][n['nodeId']]} min, duration={n['showDurationMinutes']} min, capacity={capacity}")
        for session in n["showtimes"]:
            print(f"  {session['date']}  {session['startTime']}–{session['endTime']}  arrive by {session['latestArrivalTime']}")
    if args.check_history:
        print("Historical facility names matched:", validate_history_names(args.data_dir))
    if args.export:
        args.export.parent.mkdir(parents=True, exist_ok=True)
        args.export.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Exported:", args.export)
    print(f"Park: {_hm(PARK_OPEN_MIN)}–{_hm(PARK_CLOSE_MIN)}; ride queues close at {_hm(QUEUE_CUTOFF_MIN)}")
    if args.visit_date:
        print("Visit date:", args.visit_date, "Day type:", classify_day(args.visit_date))
    if args.operations:
        args.operations.mkdir(parents=True, exist_ok=True)
        profiles, counts = build_wait_profiles(args.data_dir, include_zero=args.include_zero,
            filtered_csv=args.operations / 'uss_waittimes_1000_2000.csv')
        for kind, profile in profiles.items():
            (args.operations / (kind + '.json')).write_text(json.dumps(profile, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        closure = build_ride_closure_profile(profiles["weekday"])
        (args.operations / "ride_closure.json").write_text(json.dumps(closure, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("History counts:", counts)
        print("Simulated closure:", closure["closedAttractionIds"])
        print("Exported operations:", args.operations.resolve())
    print("14 ATTRACTIONS + 3 SHOWS + 1 ENTRANCE READY. Use show-aware operations for route search.")


if __name__ == "__main__":
    main()
