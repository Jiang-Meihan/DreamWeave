from datetime import timedelta
from heapq import heappop, heappush

from park_data import attraction_nodes


class RouteCalculator:
    def __init__(self, park_map, operations, entry, deadline):
        self.attractions = attraction_nodes(park_map)
        self.operations = operations
        self.entry = entry
        self.deadline = deadline
        self.graph = {node["nodeId"]: [] for node in park_map["nodes"]}
        for edge in park_map["edges"]:
            a, b, minutes = edge["fromNodeId"], edge["toNodeId"], edge["walkingMinutes"]
            self.graph[a].append((b, minutes))
            self.graph[b].append((a, minutes))
        self.distances = {}

    def walk(self, source, destination):
        if source not in self.distances:
            distances = {source: 0}
            queue = [(0, source)]
            while queue:
                minutes, node = heappop(queue)
                if minutes != distances[node]:
                    continue
                for neighbor, cost in self.graph[node]:
                    if minutes + cost < distances.get(neighbor, float("inf")):
                        distances[neighbor] = minutes + cost
                        heappush(queue, (minutes + cost, neighbor))
            self.distances[source] = distances
        return self.distances[source].get(destination)

    def calculate(self, start, order):
        now = self.entry
        stops = []
        for index, ride_id in enumerate(order, 1):
            walking = self.walk(start, ride_id)
            if walking is None:
                return None
            arrival = now + timedelta(minutes=walking)
            operating = self.operations.for_arrival(ride_id, arrival)
            if operating is None or operating["status"] != "OPEN":
                return None
            wait = operating["waitMinutes"]
            duration = self.attractions[ride_id]["rideDurationMinutes"]
            departure = arrival + timedelta(minutes=wait + duration)
            if departure > self.deadline:
                return None
            stops.append({
                "stopOrder": index, "attractionId": ride_id,
                "arrivalTime": arrival.isoformat(), "departureTime": departure.isoformat(),
                "walkMinutes": walking, "waitMinutes": wait, "rideMinutes": duration
            })
            start, now = ride_id, departure
        return {"strategy": "SHORTEST_TIME", "attractionIds": list(order), "stops": stops,
                "totalMinutes": int((now - self.entry).total_seconds() // 60)}


def reference_search(calculator, start, required, preferred):
    # Local reference search for the three-attraction integration fixture.
    from itertools import permutations

    orders = permutations(sorted(required)) if required else ((ride,) for ride in sorted(preferred))
    routes = (calculator.calculate(start, order) for order in orders)
    return min((route for route in routes if route is not None),
               key=lambda route: (route["totalMinutes"], route["attractionIds"]), default=None)
