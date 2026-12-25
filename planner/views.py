import json
from datetime import datetime

from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .errors import TripError
from .towns import suggest_towns
from .trip import plan_trip, prepare_trip

SPACINGS = ["10", "25", "50"]
HEAVIEST_LOAD = 80_000  # pounds


@require_GET
def towns_api(request):
    """GET /api/towns/?q=san f  Suggestions for the Start and Finish boxes."""
    return JsonResponse({"towns": suggest_towns(request.GET.get("q", ""))})


@require_GET
def routes_api(request):
    """Step 1: GET /api/routes/ with the form. Says which weather we need.

    Example: ?start=..&finish=..&departure=2026-12-24T08:00&load=..&spacing=25
    """
    try:
        trip, load = read_trip(request)
    except TripError as error:
        return JsonResponse({"error": str(error)}, status=error.status)
    return JsonResponse({"weather_request": trip["weather_request"]})


@require_POST
def plan_api(request):
    """Step 2: POST /api/plan/ with the same form, and the weather in the body."""
    try:
        trip, load = read_trip(request)
        body = read_body(request)
        # If the routes are not the same as in step 1, the weather is for other places.
        if body.get("weather_request") != trip["weather_request"]:
            raise TripError("The routes have changed. Please search again.")
        plan = plan_trip(trip, body.get("weather"), load)
    except TripError as error:
        return JsonResponse({"error": str(error)}, status=error.status)
    return JsonResponse(plan)


def read_trip(request):
    """Both steps start the same way. The second time, the routes are remembered."""
    form = read_form(request.GET)
    load = form.pop("load")
    return prepare_trip(**form), load


def read_body(request):
    """Return the JSON the browser sent."""
    try:
        body = json.loads(request.body)
    except RequestDataTooBig as error:
        raise TripError("The weather data is too large.") from error
    except (ValueError, RecursionError) as error:
        raise TripError("The weather data could not be read.") from error

    if not isinstance(body, dict):
        raise TripError("The weather data could not be read.")
    return body


def read_form(query):
    """Check what the user typed and return it in the right types."""
    start = query.get("start", "").strip()
    finish = query.get("finish", "").strip()
    if not start or not finish:
        raise TripError("Please give both a start and a finish location.")
    if start.lower() == finish.lower():
        raise TripError("The start and the finish are the same place.")

    if query.get("spacing") not in SPACINGS:
        raise TripError("Checkpoint spacing must be 10, 25 or 50 miles.")

    return {
        "start": start,
        "finish": finish,
        "departure": read_departure(query.get("departure", "")),
        "load": read_load(query.get("load", "")),
        "spacing": int(query["spacing"]),
    }


def read_departure(text):
    try:
        departure = datetime.strptime(text, "%Y-%m-%dT%H:%M")
    except ValueError as error:
        raise TripError("Please give a departure date and time.") from error

    this_year = datetime.now().year
    # Around New Year, the server and the start place can be in different years.
    if not this_year - 1 <= departure.year <= this_year + 1:
        raise TripError("The departure must be within the next two weeks.")
    return departure


def read_load(text):
    try:
        load = float(text)
    except ValueError as error:
        raise TripError("Please give the load weight as a number.") from error

    if not 0 <= load <= HEAVIEST_LOAD:
        raise TripError(f"The load must be between 0 and {HEAVIEST_LOAD:,} lb.")
    return load
