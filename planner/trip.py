"""Plan a whole trip: places, routes, weather, risk and recommendation."""

from datetime import UTC, datetime, timedelta
from math import ceil

from .checkpoints import make_checkpoints
from .errors import TripError
from .geocoding import find_place
from .recommend import explain, rank_routes, summarize_risk
from .risk import LEVEL_NAMES, heat_value, rate_weather, wind_level
from .routing import ROUTES_WANTED, get_routes
from .weather import check_forecast_reaches, get_time_zone, get_weather

SLIDER_HOURS = 48
MOST_WEATHER_PLACES = 500  # Open-Meteo allows 600 places per minute
MOST_LINE_POINTS = 2000  # enough for a smooth line on the map


def plan_trip(start, finish, departure, load, spacing):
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

    share = add_weather(checkpoints, first_hour)
    for checkpoint in checkpoints:
        add_risk(checkpoint, first_hour, load)

    for route in routes:
        route.update(summarize_risk(route["checkpoints"]))
    ranked = rank_routes(routes)

    slider_times = [first_hour + timedelta(hours=h) for h in range(SLIDER_HOURS + 1)]
    return {
        "start": start,
        "finish": finish,
        "departure": show_time(departure, zone),
        "time_zone": str(zone),
        "can_travel": ranked[0]["no_travel_miles"] == 0,
        "recommendation": explain(ranked),
        "notes": make_notes(ranked, share, spacing),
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


def add_weather(checkpoints, first_hour):
    """Give every checkpoint its hourly weather, with one request for all.

    A very long trip has more checkpoints than the free weather service allows.
    Then two (or more) neighbours share one forecast. Returns how many share.
    """
    last_eta = max(checkpoint["eta"] for checkpoint in checkpoints)
    trip_hours = hours_between(first_hour, last_eta)
    check_forecast_reaches(first_hour + timedelta(hours=trip_hours + 1))
    hours = max(trip_hours, SLIDER_HOURS) + 1

    share = ceil(len(checkpoints) / MOST_WEATHER_PLACES)
    weather = get_weather(checkpoints[::share], first_hour, hours)
    for index, checkpoint in enumerate(checkpoints):
        checkpoint["hourly_weather"] = weather[index // share]
    return share


def add_risk(checkpoint, first_hour, load):
    """Rate the weather at the hour the truck arrives, and all slider hours."""
    hourly_weather = checkpoint.pop("hourly_weather")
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
