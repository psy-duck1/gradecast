# Gradecast

A weather-aware truck trip planner built with React, Django and Leaflet. Compare the forecast a truck will encounter at each checkpoint, inspect the miles exposed to adverse weather, and scrub through the next 48 hours along the corridor.

[Open the hosted planner](https://gradecast-hgt2.onrender.com) · [Download the 5-minute walkthrough](https://raw.githubusercontent.com/psy-duck1/gradecast/main/docs/gradecast-walkthrough.mp4) · [Read the transcript](docs/walkthrough.md)

## Run locally

Use Python 3.12 and Node 22.12 or newer. The frontend build and Django API share an origin. The application needs no database or API keys.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm ci
npm run build
python manage.py runserver
```

Open [localhost:8000](http://localhost:8000). For frontend development, keep Django running and start `npm run dev` in a second terminal. Vite proxies API requests to Django.

```sh
python manage.py test planner
python manage.py check
npm run build
```

## Try a trip

The opening example follows three recorded OSRM routes from Denver to Fort Collins, including alternatives through Boulder and Greeley. Its hourly weather is simulated. Ten-mile checkpoints reveal the wind band across the direct route. Select that route, open **Checkpoints**, then compare the same trip at 41,000 lb to see how wind changes the risk classification. Use the slider to explore how each corridor changes through hour 48.

Select **Live forecast** for real trips. Enter city names, a city and full state or country name, or latitude and longitude. Disambiguate common city names. Departure and displayed arrivals use the browser’s time zone. Live trips support departures within 12 days and individual road routes up to 2,500 miles. Checkpoint popups and the table always show conditions at arrival. The heatmap shows all corridors at one selected forecast hour.

## How route selection works

1. Django resolves the endpoints with Open-Meteo and requests alternative road geometries from OSRM. When OSRM returns fewer than three options, the planner tries routable intermediate waypoints on either side of the direct corridor. It rejects closely overlapping fallback geometry and detours exceeding 1.8 times the first route’s distance. Some road networks offer fewer than three distinct paths.
2. The planner walks the routing engine’s annotated segment distances to place checkpoints at 10, 25 or 50 mile intervals, including both endpoints. Interpolated cumulative segment duration determines the ETA. The route time excludes traffic delays, mandatory breaks and stops.
3. Nearby coordinates are rounded to 0.001 degrees for weather lookup. Forecast calls batch up to sixteen locations. The forecast hour containing each UTC arrival supplies 10 m wind speed, rain plus showers, and snowfall. When Open-Meteo is unavailable on a US corridor, Django requests an independent National Weather Service grid forecast. NWS wind values use km/h, while liquid precipitation and snowfall are accumulated millimeters over specified intervals. The planner converts them to mph and average inches per hour. For mixed precipitation, the liquid-equivalent amount supplies a conservative rain-risk estimate. The interface names the active provider. Missing coverage aborts the comparison. A second hourly series supplies the map overlay. Moving the slider makes no API requests.
4. Each checkpoint takes the worst of wind, rain, snow and load-adjusted wind risk. Each half of a segment inherits the closest endpoint’s risk. This partitions the full trip distance, including a partial final interval. Average risk is the distance-weighted mean on a 0–4 scale.
5. A route containing No Travel mileage is ineligible. Eligible routes sort by Severe miles, High miles, average risk and travel time, in that order. If every route has No Travel exposure the app withholds its recommendation. Blocked options sort by No Travel mileage first.

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind, mph | <25 | [25,35) | [35,45) | [45,55) | ≥55 |
| Rain, in/hr | <0.10 | [0.10,0.25) | [0.25,0.50) | [0.50,1.00] | >1.00 |
| Snow, in/hr | <0.5 | [0.5,1) | [1,2) | [2,3] | >3 |

Shared precipitation boundaries take the higher risk. The explicit strict upper thresholds keep exactly 1 inch of rain and 3 inches of snow in Severe. Winds from 45 to below 55 mph trigger No Travel above 30,000 lb. Winds from 35 to below 45 mph trigger Severe above 40,000 lb.

## Deployment

The multi-stage Dockerfile builds the React bundle and serves it alongside Django using Gunicorn and WhiteNoise. Import the GitHub repository as a Render Blueprint using the included `render.yaml`. Render supplies the host and a generated secret. The health endpoint is `/health`. For another Docker host, set `PORT`, `ALLOWED_HOSTS` (comma-separated hostnames) and `DJANGO_SECRET_KEY`.

## Operating limits

Public routing and forecast endpoints have availability and usage limits. Responses are cached per worker for 24 hours for routing and city search and 15 minutes for weather. Denser sampling increases the number of forecasts required. The heatmap visualizes checkpoint risk along roads and does not estimate weather outside the corridor. The OSRM driving profile supplies general road routes. A fleet deployment needs a truck-aware routing provider for bridge heights, axle limits, hazardous cargo and vehicle-specific restrictions.

Road geometry and map data © OpenStreetMap contributors. [NWS gridpoint documentation](https://weather-gov.github.io/api/gridpoints) · [OSRM API](https://project-osrm.org/docs/v5.24.0/api/) · [Open-Meteo forecast documentation](https://open-meteo.com/en/docs) · [OpenStreetMap attribution](https://www.openstreetmap.org/copyright)
