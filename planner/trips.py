import json
import math
from bisect import bisect_left
from datetime import UTC, datetime, timedelta
from itertools import accumulate
from pathlib import Path

from . import nws, providers
from .risk import ranking, risk, summarize

MILE = 1609.344


def sample_route(raw, spacing):
    coords = raw["geometry"]["coordinates"]
    segments = [leg["annotation"] for leg in raw["legs"]]
    distance = list(
        accumulate((v for leg in segments for v in leg["distance"]), initial=0)
    )
    duration = list(
        accumulate((v for leg in segments for v in leg["duration"]), initial=0)
    )
    if (
        len(distance) != len(coords)
        or len(duration) != len(coords)
        or distance[-1] <= 0
        or duration[-1] <= 0
    ):
        raise providers.ProviderError("Routing returned an incomplete road geometry.")
    length = raw["distance"] / MILE
    marks = [i * spacing for i in range(math.ceil(length / spacing))] + [length]
    points = []
    for mile in marks:
        target = mile / length * distance[-1]
        j = min(len(coords) - 1, max(1, bisect_left(distance, target)))
        fraction = (
            (target - distance[j - 1]) / (distance[j] - distance[j - 1])
            if distance[j] > distance[j - 1]
            else 0
        )
        xy = [a + fraction * (b - a) for a, b in zip(coords[j - 1], coords[j])]
        elapsed = (
            (duration[j - 1] + fraction * (duration[j] - duration[j - 1]))
            / duration[-1]
            * raw["duration"]
        )
        points.append(
            {"coord": xy, "mile": mile, "elapsed": elapsed, "vertex": j - 1 + fraction}
        )
    return points


def weather_at(series, instant):
    hour = instant.replace(minute=0, second=0, microsecond=0)
    # Use the forecast hour containing the estimated arrival.
    try:
        return series[hour]
    except KeyError as exc:
        raise providers.ProviderError(
            "Forecast coverage ends before the requested trip or map horizon."
        ) from exc


def sample_weather(coords, departure, last):
    start = departure.replace(minute=0, second=0, microsecond=0)
    series = {}
    for lon, lat in coords:
        hours = {}
        for h in range(math.ceil((last - start).total_seconds() / 3600) + 2):
            band = math.exp(
                -(((lon + 104.98 + (h % 24) * 0.009) / 0.105) ** 2)
                - ((lat - 40.22) / 0.23) ** 2
            )
            wind = round(14 + 29 * band + 3 * math.sin(h / 4), 1)
            hours[start + timedelta(hours=h)] = (wind, round(0.34 * band, 2), 0)
        series[lon, lat] = hours
    return series


def plan(params):
    mode = params.get("mode", "live")
    if mode not in ("live", "example"):
        raise ValueError("Choose a valid data source.")
    spacing = int(params.get("spacing", 25))
    load = float(params.get("load", 36000))
    if spacing not in (10, 25, 50) or not 0 <= load <= 200000:
        raise ValueError(
            "Use a 10, 25 or 50 mile interval and a load between 0 and 200,000 lb."
        )
    departure = datetime.fromisoformat(params["departure"])
    if departure.tzinfo is None:
        raise ValueError("Departure requires a time zone.")
    departure = departure.astimezone(UTC)
    now = datetime.now(UTC)
    if mode == "example":
        raw = json.loads(Path(__file__).with_name("example.json").read_text())
        origin, destination = "Denver, Colorado", "Fort Collins, Colorado"
        names = ["Interstate 25", "Via Boulder", "Via Greeley"]
    else:
        if departure < now - timedelta(minutes=5) or departure > now + timedelta(
            days=12
        ):
            raise ValueError("Choose a future departure within 12 days.")
        places = [params.get(k, "").strip() for k in ("origin", "destination")]
        if any(not p or len(p) > 160 for p in places):
            raise ValueError("Enter a city or coordinates for each endpoint.")
        (a, origin), (b, destination) = map(providers.geocode, places)
        if a == b:
            raise ValueError("Choose two different endpoints.")
        raw = providers.corridors(a, b)
        names = [
            r["legs"][0].get("summary") or f"Road option {i + 1}"
            for i, r in enumerate(raw)
        ]
    routes = []
    for i, r in enumerate(raw):
        if r["distance"] > 2500 * MILE or r["distance"] < 1:
            raise ValueError("Choose a road trip between 1 meter and 2,500 miles.")
        routes.append(
            {
                "id": i,
                "name": names[i],
                "geometry": r["geometry"]["coordinates"],
                "miles": r["distance"] / MILE,
                "seconds": r["duration"],
                "points": sample_route(r, spacing),
            }
        )
    last = departure + timedelta(
        seconds=max(48 * 3600, *(r["seconds"] for r in routes))
    )
    locations = list(
        dict.fromkeys(
            tuple(round(v, 3) for v in p["coord"]) for r in routes for p in r["points"]
        )
    )
    if mode == "example":
        source = "Example"
        weather = sample_weather(locations, departure, last)
    else:
        source = "Open-Meteo"
        try:
            weather = providers.forecast(locations, departure, last)
        except providers.ProviderError:
            # NWS provides an independent forecast within its US service area.
            if not all(
                -180 <= lon <= -64 and 17 <= lat <= 72 for lon, lat in locations
            ):
                raise
            weather = nws.forecast(locations)
            source = "National Weather Service"
    for route in routes:
        for point in route["points"]:
            series = weather[tuple(round(v, 3) for v in point["coord"])]
            eta = departure + timedelta(seconds=point["elapsed"])
            observed = weather_at(series, eta)
            point.update(
                eta=eta.isoformat(),
                weather=observed,
                risk=risk(*observed, load),
                hours=[
                    risk(*weather_at(series, departure + timedelta(hours=h)), load)
                    for h in range(49)
                ],
            )
        route["exposure"], route["average"] = summarize(route["points"])
    routes.sort(key=ranking)
    return {
        "routes": routes,
        "origin": origin,
        "destination": destination,
        "departure": departure.isoformat(),
        "mode": mode,
        "source": source,
        "load": load,
        "spacing": spacing,
        "recommended": routes[0]["id"] if routes[0]["exposure"][4] == 0 else None,
    }
