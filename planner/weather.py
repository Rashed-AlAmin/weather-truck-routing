"""Get hourly weather from the free Open-Meteo API."""

from datetime import UTC, datetime, time, timedelta
from hashlib import sha256
from zoneinfo import ZoneInfo

import requests
from django.core.cache import cache

from .errors import ServiceError, TripError

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HEADERS = {"User-Agent": "weather-route-app"}
FORECAST_DAYS = 16  # today and the next 15 days
CACHE_SECONDS = 30 * 60
TIMEOUT = (3, 30)  # seconds to connect, seconds to answer


def get_time_zone(place):
    """Return the time zone of a place, for example America/Denver."""
    cache_key = f"zone:{place['latitude']},{place['longitude']}"
    name = cache.get(cache_key)

    if name is None:
        data = {
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "timezone": "auto",
        }
        name = call_open_meteo(data)["timezone"]
        cache.set(cache_key, name)

    return ZoneInfo(name)


def check_forecast_reaches(last_moment):
    """Stop with a clear message if the forecast ends before this moment."""
    last_day = datetime.now(UTC).date() + timedelta(days=FORECAST_DAYS - 1)
    forecast_end = datetime.combine(last_day, time(23), UTC)

    if last_moment > forecast_end:
        raise TripError(
            f"The weather forecast only reaches {forecast_end:%B} {forecast_end.day}. "
            "Please choose an earlier departure."
        )


def get_weather(places, first_hour, hours):
    """Return the weather of every place for each hour, starting at first_hour."""
    data = {
        "latitude": ",".join(f"{place['latitude']:.4f}" for place in places),
        "longitude": ",".join(f"{place['longitude']:.4f}" for place in places),
        "hourly": "wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",  # this also changes snowfall from cm to inches
        "timezone": "GMT",
        "start_hour": f"{first_hour:%Y-%m-%dT%H:%M}",
        "end_hour": f"{first_hour + timedelta(hours=hours):%Y-%m-%dT%H:%M}",
    }
    cache_key = "weather:" + sha256(str(data).encode()).hexdigest()
    weather = cache.get(cache_key)

    if weather is None:
        answers = call_open_meteo(data)
        if len(places) == 1:
            answers = [answers]
        weather = [read_hours(answer["hourly"]) for answer in answers]
        cache.set(cache_key, weather, CACHE_SECONDS)

    return weather


def call_open_meteo(data):
    """Send the places in the request body, because a long URL is refused."""
    try:
        response = requests.post(FORECAST_URL, data=data, headers=HEADERS, timeout=TIMEOUT)
        answer = response.json()
    except requests.RequestException as error:
        message = "The weather service is not available. Please try again."
        raise ServiceError(message) from error

    if response.status_code == 429:
        raise ServiceError("The free weather limit is reached. Please try again later.")
    if response.status_code != 200:
        raise ServiceError("The weather service could not answer this request.")
    return answer


def read_hours(hourly):
    """Return a list with the wind, rain and snow of each hour.

    Open-Meteo gives wind at the start of the hour, but the rain and snow marked
    "15:00" fell between 14:00 and 15:00. So for 14:00 we read the next row.
    """
    if any(value is None for values in hourly.values() for value in values):
        raise ServiceError("The weather forecast has a gap on this trip.")

    hours = []
    for index in range(len(hourly["time"]) - 1):
        rain = hourly["rain"][index + 1] + hourly["showers"][index + 1]
        hours.append(
            {
                "wind": hourly["wind_speed_10m"][index],
                "rain": round(rain, 3),
                "snow": hourly["snowfall"][index + 1],
            }
        )
    return hours
