"""Hourly risk inputs from US National Weather Service gridpoint intervals."""

import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from django.utils.dateparse import parse_duration

from .providers import ProviderError, fetch


def hourly(layer, unit, divisor, accumulated):
    if layer["uom"] != unit:
        raise ProviderError("The NWS grid returned unexpected measurement units.")
    result = {}
    for record in layer["values"]:
        value = record["value"]
        if value is None or not math.isfinite(value) or value < 0:
            continue
        timestamp, interval = record["validTime"].split("/")
        start = datetime.fromisoformat(timestamp)
        period = parse_duration(interval)
        if not period or period.total_seconds() <= 0:
            raise ProviderError("The NWS grid returned an invalid forecast interval.")
        hours = period.total_seconds() / 3600
        rate = value / divisor
        if accumulated:
            rate /= hours
        for offset in range(math.ceil(hours)):
            result[start + timedelta(hours=offset)] = rate
    return result


def grid(coord):
    lon, lat = coord
    point = fetch(
        "NWS point lookup", f"https://api.weather.gov/points/{lat},{lon}", {}, 86400
    )
    meta = point["properties"]
    url = f"https://api.weather.gov/gridpoints/{meta['gridId']}/{int(meta['gridX'])},{int(meta['gridY'])}"
    data = fetch("NWS grid forecast", url, {}, 1800)["properties"]
    wind = hourly(data["windSpeed"], "wmoUnit:km_h-1", 1.609344, False)
    liquid = hourly(data["quantitativePrecipitation"], "wmoUnit:mm", 25.4, True)
    snow = hourly(data["snowfallAmount"], "wmoUnit:mm", 25.4, True)
    return coord, {
        h: (wind[h], liquid[h], snow[h])
        for h in wind.keys() & liquid.keys() & snow.keys()
    }


def forecast(locations):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(grid, locations))
