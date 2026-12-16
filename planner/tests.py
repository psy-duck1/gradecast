from datetime import UTC, datetime, timedelta
from typing import ClassVar
from unittest.mock import patch

from django.test import SimpleTestCase

from .providers import ProviderError
from .risk import ranking, risk, summarize
from .trips import sample_route, weather_at


class RiskTests(SimpleTestCase):
    def test_threshold_edges(self):
        for value, level in [
            (24.99, 0),
            (25, 1),
            (35, 2),
            (45, 3),
            (54.99, 3),
            (55, 4),
        ]:
            self.assertEqual(risk(value, 0, 0, 0), level)
        for value, level in [
            (0.099, 0),
            (0.1, 1),
            (0.25, 2),
            (0.5, 3),
            (1, 3),
            (1.001, 4),
        ]:
            self.assertEqual(risk(0, value, 0, 0), level)
        for value, level in [(0.49, 0), (0.5, 1), (1, 2), (2, 3), (3, 3), (3.001, 4)]:
            self.assertEqual(risk(0, 0, value, 0), level)

    def test_load_overrides_are_strict(self):
        self.assertEqual(risk(45, 0, 0, 30000), 3)
        self.assertEqual(risk(45, 0, 0, 30001), 4)
        self.assertEqual(risk(35, 0, 0, 40000), 2)
        self.assertEqual(risk(35, 0, 0, 40001), 3)
        self.assertEqual(risk(40, 2, 0, 41000), 4)

    def test_exposure_uses_miles_and_partial_final_leg(self):
        miles, avg = summarize(
            [{"mile": 0, "risk": 0}, {"mile": 10, "risk": 3}, {"mile": 12, "risk": 4}]
        )
        self.assertEqual(miles, [5, 0, 0, 6, 1])
        self.assertAlmostEqual(avg, 22 / 12)

    def test_ranking_priorities(self):
        options = [
            ([0, 0, 0, 0, 1], 0, 1),
            ([0, 0, 0, 1, 0], 0, 1),
            ([0, 0, 1, 0, 0], 0, 1),
            ([0, 1, 0, 0, 0], 1, 1),
            ([1, 0, 0, 0, 0], 0, 2),
            ([1, 0, 0, 0, 0], 0, 1),
        ]
        rows = [{"exposure": m, "average": a, "seconds": s} for m, a, s in options]
        self.assertEqual(sorted(rows, key=ranking), list(reversed(rows)))


class TripTests(SimpleTestCase):
    params: ClassVar = {
        "mode": "example",
        "departure": "2026-11-01T09:05:00+05:30",
        "spacing": "10",
        "load": "36000",
    }

    def test_api_returns_connected_forecasts_and_one_recommendation(self):
        for spacing in (10, 25, 50):
            data = self.client.get(
                "/api/trip", {**self.params, "spacing": spacing}
            ).json()
            self.assertEqual(len(data["routes"]), 3)
            self.assertEqual(data["recommended"], data["routes"][0]["id"])
            for route in data["routes"]:
                points = route["points"]
                self.assertEqual(points[0]["mile"], 0)
                self.assertAlmostEqual(points[-1]["mile"], route["miles"])
                self.assertAlmostEqual(sum(route["exposure"]), route["miles"])
                for i, p in enumerate(points[:-1]):
                    self.assertEqual(i * spacing, p["mile"])
                    self.assertEqual(len(p["hours"]), 49)
                end = datetime.fromisoformat(points[-1]["eta"])
                start = datetime.fromisoformat(data["departure"])
                self.assertAlmostEqual((end - start).total_seconds(), route["seconds"])

    def test_eta_uses_segment_duration(self):
        raw = {
            "geometry": {"coordinates": [[0, 0], [1, 0], [2, 0]]},
            "duration": 100,
            "distance": 32186.88,
            "legs": [
                {"annotation": {"distance": [16093.44, 16093.44], "duration": [80, 20]}}
            ],
        }
        self.assertAlmostEqual(sample_route(raw, 10)[1]["elapsed"], 80)

    def test_forecast_hour_lookup(self):
        start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        self.assertEqual(
            weather_at({start: (30, 0, 0)}, start + timedelta(minutes=59)), (30, 0, 0)
        )
        with self.assertRaises(ProviderError):
            weather_at({}, start)

    def test_validation(self):
        for field, v in [
            ("load", "nan"),
            ("load", "-1"),
            ("spacing", "20"),
            ("departure", "2026-01-01"),
            ("mode", "bad"),
        ]:
            self.assertEqual(
                self.client.get("/api/trip", {**self.params, field: v}).status_code, 400
            )

    @patch("planner.trips.sample_weather")
    def test_no_route_recommended_if_every_corridor_is_blocked(self, weather):
        def storm(locations, departure, last):
            start = departure.replace(minute=0, second=0, microsecond=0)
            return {
                p: {start + timedelta(hours=i): (55, 0, 0) for i in range(50)}
                for p in locations
            }

        weather.side_effect = storm
        data = self.client.get("/api/trip", self.params).json()
        self.assertIsNone(data["recommended"])
        self.assertTrue(all(r["exposure"][4] > 0 for r in data["routes"]))

    @patch(
        "planner.trips.providers.geocode",
        side_effect=ProviderError("Weather service unavailable"),
    )
    def test_upstream_failure_is_visible(self, geocode):
        params = {
            **self.params,
            "mode": "live",
            "departure": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            "origin": "Denver",
            "destination": "Fort Collins",
        }
        self.assertEqual(self.client.get("/api/trip", params).status_code, 503)


class BackupForecastTests(SimpleTestCase):
    def test_precipitation_totals_are_distributed_over_valid_hours(self):
        from .nws import hourly

        layer = {
            "uom": "wmoUnit:mm",
            "values": [{"validTime": "2026-12-16T18:00:00+00:00/PT6H", "value": 15.24}],
        }
        values = hourly(layer, "wmoUnit:mm", 25.4, True)
        self.assertEqual(len(values), 6)
        self.assertAlmostEqual(sum(values.values()), 0.6)
        self.assertAlmostEqual(max(values.values()), 0.1)

    def test_wind_is_converted_without_dividing_by_duration(self):
        from .nws import hourly

        layer = {
            "uom": "wmoUnit:km_h-1",
            "values": [
                {"validTime": "2026-12-16T18:00:00+00:00/PT3H", "value": 40.2336}
            ],
        }
        values = hourly(layer, "wmoUnit:km_h-1", 1.609344, False)
        self.assertEqual(len(values), 3)
        self.assertAlmostEqual(min(values.values()), 25)
