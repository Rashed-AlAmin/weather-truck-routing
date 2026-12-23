"""Prepare the question for Open-Meteo and read its answer.

The browser sends the question to Open-Meteo, not this server. The free limit
counts per internet address, and a free host shares its address with other apps.
"""

from datetime import UTC, datetime, time, timedelta

from .errors import ServiceError, TripError

FORECAST_DAYS = 16  # today and the next 15 days
WEATHER_FIELDS = ["wind_speed_10m", "rain", "showers", "snowfall"]


def check_forecast_reaches(last_moment):
    """Stop with a clear message if the forecast ends before this moment."""
    last_day = datetime.now(UTC).date() + timedelta(days=FORECAST_DAYS - 1)
    forecast_end = datetime.combine(last_day, time(23), UTC)

    if last_moment > forecast_end:
        raise TripError(
            f"The weather forecast only reaches {forecast_end:%B} {forecast_end.day}. "
            "Please choose an earlier departure."
        )


def make_weather_request(places, first_hour, hours):
    """Return what the browser must send to Open-Meteo.

    We ask for one extra hour, because read_hours needs the row after each hour.
    """
    last_hour = first_hour + timedelta(hours=hours)
    return {
        "latitude": ",".join(f"{place['latitude']:.4f}" for place in places),
        "longitude": ",".join(f"{place['longitude']:.4f}" for place in places),
        "hourly": ",".join(WEATHER_FIELDS),
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",  # this also changes snowfall from cm to inches
        "timezone": "GMT",
        "start_hour": f"{first_hour:%Y-%m-%dT%H:%M}",
        "end_hour": f"{last_hour:%Y-%m-%dT%H:%M}",
    }


def read_weather(answers, place_count, hours):
    """Check the weather the browser sent, then return the hours of every place."""
    if not isinstance(answers, list) or len(answers) != place_count:
        raise TripError("The weather does not match the checkpoints. Please try again.")

    weather = []
    for hourly in answers:
        check_hourly(hourly, row_count=hours + 1)
        weather.append(read_hours(hourly))
    return weather


def check_hourly(hourly, row_count):
    """Every field must be a list with one sensible number for each hour."""
    problem = TripError("The weather data is not complete. Please try again.")

    if not isinstance(hourly, dict):
        raise problem
    for field in WEATHER_FIELDS:
        values = hourly.get(field)
        if not isinstance(values, list) or len(values) != row_count:
            raise problem
        for value in values:
            if value is None:
                raise ServiceError("The weather forecast has a gap on this trip.")
            # "Not a number" and infinity also fail the 0 to 1000 check.
            if type(value) not in [int, float] or not 0 <= value <= 1000:
                raise problem


def read_hours(hourly):
    """Return a list with the wind, rain and snow of each hour.

    Open-Meteo gives wind at the start of the hour, but the rain and snow marked
    "15:00" fell between 14:00 and 15:00. So for 14:00 we read the next row.
    """
    hours = []
    for index in range(len(hourly["rain"]) - 1):
        rain = hourly["rain"][index + 1] + hourly["showers"][index + 1]
        hours.append(
            {
                "wind": hourly["wind_speed_10m"][index],
                "rain": round(rain, 3),
                "snow": hourly["snowfall"][index + 1],
            }
        )
    return hours
