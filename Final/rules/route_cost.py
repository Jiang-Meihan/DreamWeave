"""Shared rules, retaining original map, modes, show windows and buffers."""
import numpy as np
from rules.data_loader import MINUTES
from rules.route_rules import OPEN_TIME, QUEUE_CUTOFF, RIDE_COUNT, MODE_REST, RELAXED_OPTIONAL_WAIT

class Park:

    def __init__(self, park):
        self.nodes = [n for n in park['nodes'] if n['nodeType'] == 'ATTRACTION'] + [n for n in park['nodes'] if n['nodeType'] == 'SHOW']
        self.ids = [n['nodeId'] for n in self.nodes]
        self.names = [n['nameEn'] for n in self.nodes]
        self.zones = [n.get('zoneId') for n in self.nodes]
        self.n = len(self.ids)
        self.entrance = self.n
        idx = {v: i for i, v in enumerate(self.ids + ['entrance_main'])}
        self.walk = np.full((self.n + 1, self.n), 999, dtype=int)
        for e in park['edges']:
            if e['fromNodeId'] in idx and e['toNodeId'] in self.ids:
                self.walk[idx[e['fromNodeId']], idx[e['toNodeId']]] = e['walkingMinutes']
        self.duration = np.array([n['rideDurationMinutes'] for n in self.nodes])
        self.shows = [n.get('showtimes', []) for n in self.nodes]

    def zone_reentries(self, route):
        """Count each return to a previously visited zone after visiting another."""
        seen = set()
        previous = None
        reentries = 0
        for stop in route:
            zone = self.zones[stop]
            if zone is None or zone == previous:
                continue
            if zone in seen:
                reentries += 1
            seen.add(zone)
            previous = zone
        return reentries

    def tables(self, waits):
        arrival = self.walk[:, :, None] + MINUTES[None, None, :]
        w = np.zeros_like(arrival)
        finish = np.full_like(arrival, 9999)
        for i in range(self.n):
            ar = arrival[:, i, :]
            if i < RIDE_COUNT:
                w[:, i, :] = waits[i, np.clip(ar - OPEN_TIME, 0, 600)]
                finish[:, i, :] = np.where(ar < QUEUE_CUTOFF, ar + w[:, i, :] + self.duration[i], 9999)
            else:
                for s in reversed(self.shows[i]):
                    ok = ar <= s['latestArrivalMinute']
                    finish[:, i, :] = np.where(ok, s['endMinute'], finish[:, i, :])
                    w[:, i, :] = np.where(ok, s['startMinute'] - ar, w[:, i, :])
        return (finish.tolist(), w.tolist(), arrival)

class Problem:

    def __init__(self, park, tables, now, end, origin, required, candidates, mode, visited=False):
        self.park = park
        self.now = now
        self.end = end
        self.origin = origin
        self.req = frozenset(required)
        self.candidates = tuple(candidates)
        self.mode = mode
        self.rest = MODE_REST[mode]
        self.first_rest = self.rest if visited else 0
        f, w, a = tables
        self.finish = f
        self.wait = w
        self.arrival = a
        self.minservice = {i: int(park.duration[i]) for i in candidates}

    def step(self, origin, i, t, rest):
        d = t + rest - OPEN_TIME
        if not 0 <= d <= 600:
            return 9999
        if self.mode == 'relaxed' and i not in self.req and (self.wait[origin][i][d] > RELAXED_OPTIONAL_WAIT):
            return 9999
        return self.finish[origin][i][d]

    def evaluate(self, route):
        t = self.now
        origin = self.origin
        rest = self.first_rest
        for i in route:
            t = self.step(origin, i, t, rest)
            if t > self.end:
                return None
            origin = i
            rest = self.rest
        return t

    def walking_minutes(self, route):
        origin = self.origin
        total = 0
        for stop in route:
            total += int(self.park.walk[origin, stop])
            origin = stop
        return total

    def burden(self, route):
        """Total queue/show waiting plus walking; excludes rest and experience."""
        t, origin, rest = self.now, self.origin, self.first_rest
        cost = 0
        for i in route:
            cost += self.wait[origin][i][t+rest-OPEN_TIME] + int(self.park.walk[origin,i])
            t = self.step(origin, i, t, rest)
            origin, rest = i, self.rest
        return cost

    def key(self, route, t):
        # Lexicographic: more projects first, then mode-specific cost.
        return (-len(route), t-self.now if self.mode == 'full' else self.burden(route))

    def energy(self, route, t):
        # One extra project outweighs every possible secondary cost difference.
        return self.key(route, t)[1] - (self.end-self.now+1)*len(route)
