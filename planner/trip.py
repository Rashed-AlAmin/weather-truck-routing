"""Plan a whole trip in two steps, because the browser gets the weather.

1. prepare_trip: places, routes and checkpoints, and which weather we need.
2. plan_trip: the weather is here, so rate the risk and recommend a route.
"""

from datetime import UTC, datetime, timedelta
from math import ceil

from .checkpoints import make_checkpoints
from .errors import TripError
from .geocoding import find_place
from .recommend import explain, rank_routes, summarize_risk
from .risk import LEVEL_NAMES, heat_value, rate_weather, wind_level
from .routing import ROUTES_WANTED, get_routes
from .time_zone import get_time_zone
from .weather import check_forecast_reaches, make_weather_request, read_weather

SLIDER_HOURS = 48
MOST_WEATHER_PLACES = 500  # Open-Meteo allows 600 places per minute
MOST_LINE_POINTS = 2000  # enough for a smooth line on the map


def prepare_trip(start, finish, departure, spacing):
    """The departure is the clock time at the start place, without a time zone."""
    start, finish = find_place(start), find_place(finish)
    zone = get_time_zone(start)
    departure = departure.replace(tzinfo=zone).astimezone(UTC)
    first_hour = departure.replace(minute=0)
    check_departure(departure, first_hour)

    routes = []
    checkpoints = []
    for points in get_routes(start, finish):
        route = make_route(points, spacing, departure)
        routes.append(route)
        checkpoints += route["checkpoints"]

    hours = count_weather_hours(checkpoints, first_hour)
    # A very long trip has more checkpoints than the free weather service allows.
    # Then two (or more) neighbours share one forecast.
    share = ceil(len(checkpoints) / MOST_WEATHER_PLACES)
    weather_places = checkpoints[::share]

    return {
        "start": start,
        "finish": finish,
        "zone": zone,
        "departure": departure,
        "first_hour": first_hour,
        "routes": routes,
        "checkpoints": checkpoints,
        "hours": hours,
        "share": share,
        "place_count": len(weather_places),
        "notes": make_notes(routes, share, spacing),
        "weather_request": make_weather_request(weather_places, first_hour, hours),
    }


def plan_trip(trip, weather_answers, load):
    """Add the weather to a prepared trip, rate the risk and rank the routes."""
    zone, first_hour = trip["zone"], trip["first_hour"]
    weather = read_weather(weather_answers, trip["place_count"], trip["hours"])

    for index, checkpoint in enumerate(trip["checkpoints"]):
        hourly_weather = weather[index // trip["share"]]
        add_risk(checkpoint, hourly_weather, first_hour, load)

    for route in trip["routes"]:
        route.update(summarize_risk(route["checkpoints"]))
    ranked = rank_routes(trip["routes"])

    slider_times = [first_hour + timedelta(hours=h) for h in range(SLIDER_HOURS + 1)]
    return {
        "start": trip["start"],
        "finish": trip["finish"],
        "departure": show_time(trip["departure"], zone),
        "time_zone": str(zone),
        "can_travel": ranked[0]["no_travel_miles"] == 0,
        "recommendation": explain(ranked),
        "notes": trip["notes"],
        "slider_times": [show_time(moment, zone) for moment in slider_times],
        "routes": [show_route(route, zone) for route in ranked],
    }


def check_departure(departure, first_hour):
    if departure < datetime.now(UTC):
        raise TripError("The departure time is in the past at the start place.")
    check_forecast_reaches(first_hour + timedelta(hours=SLIDER_HOURS + 1))


def make_route(points, spacing, departure):
    """Start with the facts that do not need the weather."""
    trip_miles, trip_hours = points[-1][2], points[-1][3]
    return {
        "miles": round(trip_miles, 1),
        "hours": round(trip_hours, 2),
        "arrival": departure + timedelta(hours=trip_hours),
        "line": make_line(points),
        "checkpoints": make_checkpoints(points, spacing, departure),
    }


def count_weather_hours(checkpoints, first_hour):
    """Return how many hours we need: the whole trip and the whole slider."""
    last_eta = max(checkpoint["eta"] for checkpoint in checkpoints)
    trip_hours = hours_between(first_hour, last_eta)
    check_forecast_reaches(first_hour + timedelta(hours=trip_hours + 1))
    return max(trip_hours, SLIDER_HOURS) + 1


def add_risk(checkpoint, hourly_weather, first_hour, load):
    """Rate the weather at the hour the truck arrives, and all slider hours."""
    arrival_hour = hours_between(first_hour, checkpoint["eta"])

    checkpoint["weather"] = hourly_weather[arrival_hour]
    checkpoint["levels"] = rate_weather(checkpoint["weather"], load)
    checkpoint["raised_by_load"] = checkpoint["levels"]["wind"] > wind_level(
        checkpoint["weather"]["wind"], load=0
    )
    checkpoint["heat"] = [
        heat_value(weather, load) for weather in hourly_weather[: SLIDER_HOURS + 1]
    ]


def hours_between(first_hour, moment):
    """Return the number of full hours between two moments."""
    return int((moment - first_hour).total_seconds() // 3600)


def make_line(points):
    """Return [latitude, longitude, mile] points to draw, without the extra ones."""
    smallest_gap = points[-1][2] / MOST_LINE_POINTS
    line = [points[0]]
    for point in points[1:-1]:
        if point[2] - line[-1][2] >= smallest_gap:
            line.append(point)
    line.append(points[-1])
    return [[round(p[0], 5), round(p[1], 5), round(p[2], 2)] for p in line]


def make_notes(routes, share, spacing):
    """Tell the user when the result is not exactly what they asked for."""
    notes = []
    if len(routes) < ROUTES_WANTED:
        notes.append(f"Only {len(routes)} sensible route(s) found for this trip.")
    if share > 1:
        notes.append(
            f"This is a very long trip, so every {share} checkpoints next to each "
            f"other share one forecast, up to {(share - 1) * spacing} miles away."
        )
    return notes


def show_route(route, zone):
    route["arrival"] = show_time(route["arrival"], zone)
    route["checkpoints"] = [show_checkpoint(c, zone) for c in route["checkpoints"]]
    return route


def show_checkpoint(checkpoint, zone):
    levels = checkpoint["levels"]
    return {
        "mile": round(checkpoint["mile"], 1),
        "latitude": round(checkpoint["latitude"], 5),
        "longitude": round(checkpoint["longitude"], 5),
        "eta": show_time(checkpoint["eta"], zone),
        "weather": checkpoint["weather"],
        "risk": {name: LEVEL_NAMES[level] for name, level in levels.items()},
        "raised_by_load": checkpoint["raised_by_load"],
        "heat": checkpoint["heat"],
    }


def show_time(moment, zone):
    """Example: Thu Dec 24, 8:00 AM MST"""
    local = moment.astimezone(zone)
    return f"{local:%a %b} {local.day}, {local:%I:%M %p %Z}".replace(", 0", ", ")
