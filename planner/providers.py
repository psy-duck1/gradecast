import hashlib
import json
import logging
import math
import ssl
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import certifi
from django.core.cache import cache

TLS = ssl.create_default_context(cafile=certifi.where())


class ProviderError(Exception):
    pass


def fetch(service, url, params, ttl):
    address = url + ("?" + urlencode(params) if params else "")
    key = hashlib.sha256(address.encode()).hexdigest()
    stored = cache.get(key)
    if stored is not None:
        return stored
    try:
        request = Request(
            address,
            headers={
                "User-Agent": "Gradecast/1.0 (https://github.com/psy-duck1/gradecast)"
            },
        )
        with urlopen(request, timeout=12, context=TLS) as response:
            data = json.load(response)
    except HTTPError as exc:
        logging.getLogger(__name__).warning(
            "%s returned HTTP %s: %.240s",
            service,
            exc.code,
            exc.read(512).decode("utf-8", errors="replace"),
        )
        raise ProviderError(
            f"{service} declined the request (HTTP {exc.code}). Try again shortly."
        ) from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        logging.getLogger(__name__).warning(
            "%s request failed: %s", service, type(exc).__name__
        )
        raise ProviderError(f"{service} is unavailable. Try again shortly.") from exc
    cache.set(key, data, ttl)
    return data


def geocode(place):
    parts = [part.strip() for part in place.split(",")]
    if len(parts) == 2:
        try:
            lat, lon = map(float, parts)
        except ValueError:
            pass
        else:
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("Coordinates must be valid latitude, longitude pairs.")
            return [lon, lat], place
    rows = fetch(
        "City search",
        "https://geocoding-api.open-meteo.com/v1/search",
        {"name": parts[0], "count": 100, "language": "en"},
        86400,
    ).get("results", [])
    for row in rows:
        names = {
            row.get(k, "").casefold() for k in ("admin1", "country", "country_code")
        }
        if all(p.casefold() in names for p in parts[1:]):
            return [row["longitude"], row["latitude"]], ", ".join(
                filter(None, (row["name"], row.get("admin1"), row.get("country_code")))
            )
    raise ValueError(
        f"No matching city for {place}. Try the full state name or coordinates."
    )


def road(waypoints, alternatives=0):
    coords = ";".join(f"{x:.5f},{y:.5f}" for x, y in waypoints)
    data = fetch(
        "Road routing",
        "https://router.project-osrm.org/route/v1/driving/" + coords,
        {
            "geometries": "geojson",
            "overview": "full",
            "annotations": "distance,duration",
            "alternatives": alternatives,
        },
        86400,
    )
    return data.get("routes", [])


def corridors(start, end):
    routes = road([start, end], 3)[:3]
    if not routes:
        raise ValueError("No connected road route was found.")
    # OSRM often returns a single alternative. Request two nearby via corridors.
    dx, dy = end[0] - start[0], end[1] - start[1]
    scale = max(0.2, math.cos(math.radians((start[1] + end[1]) / 2)))
    for side in (-1, 1, -2, 2):
        if len(routes) == 3:
            break
        via = [
            (start[0] + end[0]) / 2 - side * dy * 0.16 / scale,
            (start[1] + end[1]) / 2 + side * dx * 0.16 * scale,
        ]
        try:
            extra = road([start, via, end])
        except ProviderError:
            continue
        if extra and extra[0]["distance"] <= routes[0]["distance"] * 1.8:
            candidate = set(map(tuple, extra[0]["geometry"]["coordinates"]))
            if all(
                len(candidate & set(map(tuple, r["geometry"]["coordinates"])))
                / len(candidate)
                < 0.95
                for r in routes
            ):
                routes.append(extra[0])
    return routes


def forecast(locations, departure, last):
    start = departure.replace(minute=0, second=0, microsecond=0)
    end = last + timedelta(hours=1)
    fields = ("wind_speed_10m", "rain", "snowfall", "showers")
    result = {}
    for offset in range(0, len(locations), 16):
        batch = locations[offset : offset + 16]
        data = fetch(
            "Weather forecast",
            "https://api.open-meteo.com/v1/forecast",
            {
                "latitude": ",".join(str(p[1]) for p in batch),
                "longitude": ",".join(str(p[0]) for p in batch),
                "hourly": ",".join(fields),
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "GMT",
                "start_date": start.date(),
                "end_date": end.date(),
            },
            900,
        )
        rows = data if isinstance(data, list) else [data]
        if len(rows) != len(batch):
            raise ProviderError("Incomplete weather coverage for this corridor.")
        for coord, row in zip(batch, rows):
            hourly = row["hourly"]
            if any(
                row["hourly_units"][field] != unit
                for field, unit in zip(fields, ("mp/h", "inch", "inch", "inch"))
            ):
                raise ProviderError(
                    "The forecast provider returned unexpected measurement units."
                )
            values = {}
            for stamp, wind, rain, snow, showers in zip(
                hourly["time"], *(hourly[k] for k in fields)
            ):
                if all(
                    isinstance(v, (int, float)) and math.isfinite(v)
                    for v in (wind, rain, snow, showers)
                ):
                    values[datetime.fromisoformat(stamp).replace(tzinfo=UTC)] = (
                        wind,
                        rain + showers,
                        snow,
                    )
            result[coord] = values
    return result
