"""Find the time zone of a place, without any outside call."""

from zoneinfo import ZoneInfo

from tzfpy import get_tz


def get_time_zone(place):
    """Return the time zone of a place, for example America/Denver."""
    # tzfpy wants longitude first.
    return ZoneInfo(get_tz(place["longitude"], place["latitude"]))
