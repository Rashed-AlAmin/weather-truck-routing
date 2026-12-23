"""Place checkpoints along a route and work out when the truck reaches them."""

from datetime import timedelta


def make_checkpoints(route, spacing, departure):
    """Return a checkpoint every 10, 25 or 50 miles, plus one at the finish."""
    trip_miles = route[-1][2]
    miles = list(range(0, int(trip_miles) + 1, spacing))
    if miles[-1] < trip_miles:
        miles.append(trip_miles)

    checkpoints = []
    next_point = 1
    for index, mile in enumerate(miles):
        # Walk along the route until we reach or pass this mile.
        while route[next_point][2] < mile:
            next_point += 1
        before, after = route[next_point - 1], route[next_point]
        latitude, longitude, hours = position_between(before, after, mile)
        checkpoints.append(
            {
                "mile": mile,
                "miles_covered": miles_covered(miles, index),
                "latitude": latitude,
                "longitude": longitude,
                "eta": departure + timedelta(hours=hours),
            }
        )
    return checkpoints


def position_between(before, after, mile):
    """Return the latitude, longitude and driving hours between two points."""
    share = 0
    if after[2] > before[2]:
        share = (mile - before[2]) / (after[2] - before[2])

    latitude = before[0] + (after[0] - before[0]) * share
    longitude = before[1] + (after[1] - before[1]) * share
    hours = before[3] + (after[3] - before[3]) * share
    return latitude, longitude, hours


def miles_covered(miles, index):
    """A checkpoint stands for the road halfway back and halfway ahead."""
    first = max(index - 1, 0)
    last = min(index + 1, len(miles) - 1)
    return (miles[last] - miles[first]) / 2
