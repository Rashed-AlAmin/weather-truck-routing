"""Call the free map services politely: one request at a time, one per second."""

import time
from threading import Lock

import requests

from .errors import ServiceError

HEADERS = {"User-Agent": "weather-route-app"}
SECONDS_BETWEEN_CALLS = 1
TIMEOUT = (3, 20)  # seconds to connect, seconds to answer

session = requests.Session()
lock = Lock()
last_call = {}


def get_json(service, url, params):
    """Return the JSON answer from a map service ("places" or "routes")."""
    with lock:
        wait_for_turn(service)
        last_call[service] = time.monotonic()
        try:
            response = session.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            return response.json()
        except requests.RequestException as error:
            message = f"The {service} service is not available. Please try again."
            raise ServiceError(message) from error


def wait_for_turn(service):
    """Sleep until one second has passed since the last call began."""
    if service in last_call:
        seconds_since = time.monotonic() - last_call[service]
        time.sleep(max(0, SECONDS_BETWEEN_CALLS - seconds_since))
