from datetime import datetime, time, timedelta, timezone
import json
from pathlib import Path
import re

PARK_TIMEZONE = timezone(timedelta(hours=8))
STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})")


def timestamp(value):
    if not isinstance(value, str) or not STAMP.fullmatch(value):
        raise ValueError("Provide an ISO 8601 timestamp with a timezone.")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(PARK_TIMEZONE)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def attraction_nodes(park_map):
    return {node["nodeId"]: node for node in park_map["nodes"] if node["nodeType"] == "ATTRACTION"}


def load_map(path):
    park_map = read_json(path)
    ids = [node["nodeId"] for node in park_map["nodes"]]
    if len(set(ids)) != len(ids) or "entrance_main" not in ids:
        raise ValueError("Map must have unique node IDs and entrance_main.")
    for edge in park_map["edges"]:
        minutes = edge["walkingMinutes"]
        if edge["fromNodeId"] not in ids or edge["toNodeId"] not in ids or type(minutes) is not int or minutes < 1:
            raise ValueError("Invalid walking edge.")
    for node in attraction_nodes(park_map).values():
        if not node["ipId"] or type(node["rideDurationMinutes"]) is not int or node["rideDurationMinutes"] < 1:
            raise ValueError("Invalid attraction.")
    return park_map


class Operations:
    def __init__(self, path, attraction_ids):
        self.raw = read_json(path)
        self.date = datetime.fromisoformat(self.raw["serviceDate"]).date()
        self.opens = self.at(self.raw["openTime"])
        self.closes = self.at(self.raw["closeTime"])
        self.updated = timestamp(self.raw["updatedAt"]).isoformat() if self.raw.get("updatedAt") else None
        self.simulated = self.raw.get("simulated", True)
        self.slots = []
        cursor = self.opens
        source_slots = self.raw.get("timeSlots", self.raw.get("slots"))
        for slot in source_slots:
            start, end = self.at(slot["startTime"]), self.at(slot["endTime"])
            records = slot.get("attractions", slot.get("operations"))
            if isinstance(records, list):
                records = {row["attractionId"]: row for row in records}
            if start != cursor or start >= end or end > self.closes or not attraction_ids <= records.keys():
                raise ValueError("Incomplete operations time slots.")
            for ride_id in attraction_ids:
                row = records[ride_id]
                status, wait = row["status"], row.get("waitMinutes")
                if status not in {"OPEN", "CLOSED"} or (status == "OPEN" and (type(wait) is not int or wait < 0)):
                    raise ValueError("Invalid attraction status or wait time.")
            self.slots.append((start, end, records))
            cursor = end
        if not self.slots or cursor != self.closes or type(self.simulated) is not bool:
            raise ValueError("Incomplete operations schedule.")

    def at(self, value):
        return datetime.combine(self.date, time.fromisoformat(value), PARK_TIMEZONE)

    def for_arrival(self, ride_id, arrival):
        for start, end, records in self.slots:
            if start <= arrival < end:
                return records[ride_id]
        return None

    def closed_entire_window(self, ride_id, start, end):
        return all(records[ride_id]["status"] == "CLOSED"
                   for left, right, records in self.slots if left < end and start < right)
