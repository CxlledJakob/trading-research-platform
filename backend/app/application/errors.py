"""Errors a use case reports to the API."""


class NotFound(Exception):
    """The requested asset, series, or run is not stored."""


class InvalidRequest(Exception):
    """The request cannot be run with the stored data or the given parameters."""
