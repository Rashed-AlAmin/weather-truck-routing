class TripError(Exception):
    """The trip cannot be planned. The message is shown to the user."""

    status = 400


class ServiceError(TripError):
    """A free outside service failed or did not answer in time."""

    status = 502
