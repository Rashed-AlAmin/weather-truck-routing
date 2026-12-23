"""Add up the risk of each route and put the best route first."""

from .risk import HIGH, LEVEL_NAMES, NO_TRAVEL, SEVERE

# The order from the assessment, with No Travel added at the top.
# Each rule has the field to compare and what we say about a route that loses.
RULES = [
    ("no_travel_miles", "more No Travel miles"),
    ("severe_miles", "more Severe miles"),
    ("high_miles", "more High miles"),
    ("average_risk", "a higher average risk"),
    ("hours", "a longer driving time"),
]


def summarize_risk(checkpoints):
    """Return the miles at each risk level and the average risk of a route."""
    miles = [0] * len(LEVEL_NAMES)
    for checkpoint in checkpoints:
        miles[checkpoint["levels"]["overall"]] += checkpoint["miles_covered"]

    # A long bad stretch counts more than a short one.
    total = sum(level * miles[level] for level in range(len(miles)))

    return {
        "level_miles": dict(zip(LEVEL_NAMES, [round(number, 1) for number in miles])),
        "no_travel_miles": round(miles[NO_TRAVEL], 1),
        "severe_miles": round(miles[SEVERE], 1),
        "high_miles": round(miles[HIGH], 1),
        # One decimal, so a tiny difference counts as a tie and time decides.
        "average_risk": round(total / sum(miles), 1),
    }


def rank_routes(routes):
    """Sort the routes, best first. A later rule only matters after a tie."""
    return sorted(routes, key=ranking_values)


def ranking_values(route):
    """The same order as RULES. Python compares the first value first; lower wins."""
    return [
        route["no_travel_miles"],
        route["severe_miles"],
        route["high_miles"],
        route["average_risk"],
        route["hours"],
    ]


def explain(ranked):
    """Say which route won, and why each other route lost against it."""
    best = ranked[0]
    if best["no_travel_miles"] > 0:
        return "Do not drive at this time. Every route has No Travel weather."

    sentences = ["Route 1 is recommended."]
    for number, route in enumerate(ranked[1:], start=2):
        sentences.append(f"Route {number} has {why_it_lost(route, best)}.")
    return " ".join(sentences)


def why_it_lost(route, best):
    """Return the first rule where this route is worse than the best one."""
    for field, reason in RULES:
        if route[field] > best[field]:
            return reason
    return "the same risk and driving time"
