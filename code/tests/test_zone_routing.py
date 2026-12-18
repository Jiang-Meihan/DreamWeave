import random
import unittest
from unittest.mock import patch

from algorithms.sa_mlp import ZONE_TIME_TOLERANCE, group_zone_stops, preferred_route, search
from rules.route_cost import Park


class SampleProblem:
    park = Park({
        "nodes": [
            {
                "nodeId": str(index),
                "nameEn": str(index),
                "nodeType": "ATTRACTION",
                "zoneId": zone,
                "rideDurationMinutes": 1,
            }
            for index, zone in enumerate(("a", "b", "a", "b"))
        ],
        "edges": [],
    })

    def __init__(self, costs, walking=None):
        self.costs = costs
        self.walking = walking or {}

    def evaluate(self, route):
        return self.costs.get(route)

    def key(self, route, finish):
        return -len(route), finish

    def energy(self, route, finish):
        return finish - 500 * len(route)

    def walking_minutes(self, route):
        return self.walking.get(route, 0)


class ZoneRoutingTests(unittest.TestCase):
    def test_counts_returns_but_not_consecutive_stops(self):
        park = SampleProblem.park
        self.assertEqual(park.zone_reentries((0, 2, 1, 3)), 0)
        self.assertEqual(park.zone_reentries((0, 1, 2)), 1)
        self.assertEqual(park.zone_reentries((0, 1, 2, 3)), 2)

    def test_grouping_preserves_stops_and_merges_the_split_zone(self):
        route = (0, 1, 2)
        grouped = group_zone_stops(route, SampleProblem.park.zones, random.Random(0))
        self.assertCountEqual(grouped, route)
        self.assertLess(grouped.index(0), grouped.index(2))
        self.assertEqual(SampleProblem.park.zone_reentries(grouped), 0)

    def test_tolerance_is_inclusive_and_does_not_drop_stops(self):
        fast, grouped, shorter = (0, 1, 2), (0, 2, 1), (0, 2)
        costs = {fast: 100, grouped: 120, shorter: 1}
        problem = SampleProblem(costs)
        self.assertEqual(preferred_route(problem, costs, ZONE_TIME_TOLERANCE), grouped)
        costs[grouped] = 121
        self.assertEqual(preferred_route(problem, costs, ZONE_TIME_TOLERANCE), fast)

    def test_walking_breaks_ties_in_zone_reentries(self):
        first, second = (0, 2, 1), (1, 0, 2)
        costs = {first: 100, second: 108}
        problem = SampleProblem(costs, {first: 11, second: 7})
        self.assertEqual(preferred_route(problem, costs, ZONE_TIME_TOLERANCE), second)

    def test_search_can_return_a_feasible_grouped_neighbour(self):
        fast, grouped = (0, 1, 2), (0, 2, 1)
        problem = SampleProblem({fast: 100, grouped: 115})
        with patch("algorithms.sa_mlp.initial", return_value=fast), \
             patch("algorithms.sa_mlp.neighbour", return_value=fast), \
             patch("algorithms.sa_mlp.group_zone_stops", return_value=grouped) as grouping:
            result = search(problem, None, 0, None, iterations=5)
        grouping.assert_called_once()
        self.assertEqual(result, grouped)


if __name__ == "__main__":
    unittest.main()
