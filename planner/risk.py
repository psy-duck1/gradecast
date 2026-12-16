"""Thresholds and distance-weighted route comparisons in US customary units."""

import itertools
from bisect import bisect_right

LEVELS = ("Low", "Moderate", "High", "Severe", "No Travel")


def risk(wind, rain, snow, load):
    wind_level = bisect_right((25, 35, 45, 55), wind)
    if wind_level == 3 and load > 30_000:
        wind_level = 4
    elif wind_level == 2 and load > 40_000:
        wind_level = 3
    rain_level = 4 if rain > 1 else bisect_right((0.1, 0.25, 0.5), rain)
    snow_level = 4 if snow > 3 else bisect_right((0.5, 1, 2), snow)
    return max(wind_level, rain_level, snow_level)


def summarize(points):
    miles = [0.0] * len(LEVELS)
    # Each checkpoint represents the half-segments nearest to it.
    for left, right in itertools.pairwise(points):
        half = (right["mile"] - left["mile"]) / 2
        miles[left["risk"]] += half
        miles[right["risk"]] += half
    return miles, sum(level * length for level, length in enumerate(miles)) / sum(miles)


def ranking(route):
    miles = route["exposure"]
    return (
        miles[4] > 0,
        miles[4],
        miles[3],
        miles[2],
        route["average"],
        route["seconds"],
    )
