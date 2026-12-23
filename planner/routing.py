"""Get three different driving routes from the free OSRM routing API.

A route is a list of points: (latitude, longitude, miles so far, hours so far).
"""

from math import cos, radians

from django.core.cache import cache

from .errors import ServiceError, TripError
from .map_requests import get_json

ROUTE_URL = "https://router.project-osrm.org/route/v1/driving"
METERS_PER_MILE = 1609.344

ONE_HOUR = 60 * 60
FIVE_MINUTES = 5 * 60

ROUTES_WANTED = 3
GOOD_TIME_RATIO = 1.5  # a good option is at most 50% slower than the fastest
LONGEST_TIME_RATIO = 2  # more than twice the time is never offered
MOST_SHARED_ROAD = 0.8  # at least 20% of the road must be different

# How far to the side of the straight line we look for another route,
# as a share of the trip length. Minus means the other side.
SIDE_STEPS = [0.1, -0.1, 0.2, -0.2, 0.3, -0.3]


def get_routes(start, finish):
    """Return up to three routes. The fastest one is first."""
    places = [start["latitude"], start["longitude"]]
    places += [finish["latitude"], finish["longitude"]]
    cache_key = "routes:" + ",".join(str(number) for number in places)
    routes = cache.get(cache_key)

    if routes is None:
        routes = find_routes(start, finish)
        # Fewer routes can mean a short problem at OSRM, so try again soon.
        complete = len(routes) == ROUTES_WANTED
        cache.set(cache_key, routes, ONE_HOUR if complete else FIVE_MINUTES)

    return routes


def find_routes(start, finish):
    """Ask OSRM for alternatives, then fill up with routes through side points."""
    found = fetch_routes([start, finish])
    if found[0][-1][2] < 1:
        raise TripError("The start and the finish are less than a mile apart.")

    routes = [found[0]]
    slow_routes = []
    for route in found[1:]:
        sort_out(route, routes, slow_routes)

    for side_step in SIDE_STEPS:
        if len(routes) >= ROUTES_WANTED:
            break
        side_point = point_beside_the_middle(start, finish, side_step)
        try:
            found = fetch_routes([start, side_point, finish])
        except TripError:
            continue  # no road there, so try the next side point
        sort_out(found[0], routes, slow_routes)

    # Not enough good routes, so use the slow ones too, the quickest first.
    for route in sorted(slow_routes, key=driving_hours):
        if not is_copy(route, routes):
            routes.append(route)

    return routes[:ROUTES_WANTED]


def sort_out(route, routes, slow_routes):
    """Keep a new route as good or slow. Drop it if it is a copy or far too slow."""
    time_ratio = driving_hours(route) / driving_hours(routes[0])

    if is_copy(route, routes) or time_ratio > LONGEST_TIME_RATIO:
        return
    if time_ratio > GOOD_TIME_RATIO:
        slow_routes.append(route)
    else:
        routes.append(route)


def driving_hours(route):
    return route[-1][3]


def is_copy(route, routes):
    return any(shared_road(route, other) > MOST_SHARED_ROAD for other in routes)


def shared_road(route, other):
    """Return how much of the route is also in the other one, from 0 to 1.

    OSRM gives exactly the same points for the same road, so we can compare them.
    """
    other_points = {(point[0], point[1]) for point in other}
    shared_miles = 0
    for previous, point in zip(route, route[1:]):
        if (point[0], point[1]) in other_points:
            shared_miles += point[2] - previous[2]
    return shared_miles / route[-1][2]


def point_beside_the_middle(start, finish, side_step):
    """Go to the middle of the trip, then step sideways."""
    latitude = (start["latitude"] + finish["latitude"]) / 2
    longitude = (start["longitude"] + finish["longitude"]) / 2

    # One degree of longitude gets shorter as we go north.
    shrink = cos(radians(latitude))
    north = finish["latitude"] - start["latitude"]
    east = (finish["longitude"] - start["longitude"]) * shrink

    return {
        "latitude": latitude + east * side_step,
        "longitude": longitude - north * side_step / shrink,
    }


def fetch_routes(places):
    """Call OSRM once. With two places it may also return alternatives."""
    # OSRM wants longitude first.
    coordinates = ";".join(f"{p['longitude']},{p['latitude']}" for p in places)
    has_side_point = len(places) == 3
    params = {
        "overview": "full",
        "geometries": "geojson",
        "annotations": "distance,duration",
        "alternatives": "false" if has_side_point else 3,
        # Allow a U-turn at the side point. We cut that part out afterwards.
        "continue_straight": "false" if has_side_point else "default",
    }
    data = get_json("routes", f"{ROUTE_URL}/{coordinates}", params)

    if data.get("code") == "NoRoute":
        raise TripError("There is no driving route between these places.")
    if data.get("code") != "Ok":
        raise ServiceError("The routing service could not plan this trip.")

    return [read_route(route) for route in data["routes"]]


def read_route(osrm_route):
    """Turn one OSRM route into our list of points."""
    miles = [0]
    hours = [0]
    for leg in osrm_route["legs"]:
        miles += [meters / METERS_PER_MILE for meters in leg["annotation"]["distance"]]
        hours += [seconds / 3600 for seconds in leg["annotation"]["duration"]]

    line = osrm_route["geometry"]["coordinates"]
    steps = [
        (latitude, longitude, step_miles, step_hours)
        for (longitude, latitude), step_miles, step_hours in zip(line, miles, hours)
    ]

    if len(osrm_route["legs"]) == 2:
        side_point_index = len(osrm_route["legs"][0]["annotation"]["distance"])
        steps = cut_out_and_back(steps, side_point_index)
    return add_up(steps)


def cut_out_and_back(steps, side_point_index):
    """Remove the detour to the side point.

    The side point is often off the main road, so the route leaves the road,
    touches the point and comes back. We look for the last spot after the side
    point that was already passed before it, and remove everything in between.
    """
    first_passed = {}
    for index in range(side_point_index):
        if spot(steps[index]) not in first_passed:
            first_passed[spot(steps[index])] = index

    # Look backwards, from the finish to the side point.
    for index in range(len(steps) - 1, side_point_index - 1, -1):
        if spot(steps[index]) in first_passed:
            leave_index = first_passed[spot(steps[index])]
            road_before = steps[: leave_index + 1]
            road_after = steps[index + 1 :]
            return road_before + road_after

    return steps


def spot(step):
    """Round a position to about 100 meters, so both sides of a road match."""
    return round(step[0], 3), round(step[1], 3)


def add_up(steps):
    """Change "miles and hours since the last point" to "since the start"."""
    route = []
    total_miles = 0
    total_hours = 0
    for latitude, longitude, step_miles, step_hours in steps:
        total_miles += step_miles
        total_hours += step_hours
        route.append((latitude, longitude, total_miles, total_hours))
    return route
