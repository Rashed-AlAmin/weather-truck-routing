"""The weather risk rules from the assessment.

A risk level is a number from 0 (Low) to 4 (No Travel), so levels can be
compared and averaged.
"""

LEVEL_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"]
LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)

# Where Moderate, High, Severe and No Travel begin.
WIND_LIMITS = [25, 35, 45, 55]  # mph
RAIN_LIMITS = [0.10, 0.25, 0.50, 1.00]  # inches per hour
SNOW_LIMITS = [0.5, 1.0, 2.0, 3.0]  # inches per hour


def rate_weather(weather, load):
    """Return the level of each condition. The worst one is the overall risk."""
    wind = wind_level(weather["wind"], load)
    rain = rain_or_snow_level(weather["rain"], RAIN_LIMITS)
    snow = rain_or_snow_level(weather["snow"], SNOW_LIMITS)
    return {"wind": wind, "rain": rain, "snow": snow, "overall": max(wind, rain, snow)}


def wind_level(wind, load):
    """Rate the wind in mph. A heavy load can raise the level."""
    moderate, high, severe, no_travel = WIND_LIMITS

    if wind >= no_travel:
        return NO_TRAVEL
    if wind >= severe:
        return NO_TRAVEL if load > 30_000 else SEVERE
    if wind >= high:
        return SEVERE if load > 40_000 else HIGH
    if wind >= moderate:
        return MODERATE
    return LOW


def rain_or_snow_level(amount, limits):
    """Rate rain or snow in inches per hour. No Travel starts above its limit."""
    moderate, high, severe, no_travel = limits

    if amount > no_travel:
        return NO_TRAVEL
    if amount >= severe:
        return SEVERE
    if amount >= high:
        return HIGH
    if amount >= moderate:
        return MODERATE
    return LOW


def heat_value(weather, load):
    """Return a smooth number from 0 to 4 for the heatmap colors.

    The whole part is the risk level. The rest shows how close the weather is
    to the next level: 24 mph wind is 0.96, which is almost Moderate.
    """
    level = rate_weather(weather, load)["overall"]
    if level == NO_TRAVEL:
        return NO_TRAVEL

    heat = max(
        progress(weather["wind"], WIND_LIMITS),
        progress(weather["rain"], RAIN_LIMITS),
        progress(weather["snow"], SNOW_LIMITS),
    )
    # A heavy load can raise the level, so keep the number inside its level.
    return round(min(max(heat, level), level + 0.99), 2)


def progress(value, limits):
    """Example for wind: 0 mph is 0, 25 mph is 1, 30 mph is 1.5, 35 mph is 2."""
    lower = 0
    for level, upper in enumerate(limits):
        if value < upper:
            return level + (value - lower) / (upper - lower)
        lower = upper
    return NO_TRAVEL
