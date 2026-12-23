"""Turn a place typed by the user into a position on the map."""

from urllib.parse import quote

from django.core.cache import cache

from .errors import ServiceError, TripError
from .map_requests import get_json

SEARCH_URL = "https://nominatim.openstreetmap.org/search"


def find_place(text):
    """Return the name, latitude and longitude of a place such as "Denver, CO"."""
    cache_key = "place:" + quote(text.lower())
    place = cache.get(cache_key)

    if place is None:
        place = search_openstreetmap(text)
        cache.set(cache_key, place)

    return place


def search_openstreetmap(text):
    params = {"q": text, "addressdetails": 1, "format": "jsonv2", "limit": 1}
    results = get_json("places", SEARCH_URL, params)

    if not isinstance(results, list):
        raise ServiceError("The place search did not work. Please try again.")
    if not results or results[0]["address"].get("country_code") != "us":
        raise TripError(f'Could not find "{text}" in the USA. Try adding the state.')

    return {
        "name": results[0]["display_name"],
        "latitude": float(results[0]["lat"]),
        "longitude": float(results[0]["lon"]),
    }
