
class CourierError(Exception):
    """Base exception for all courier client errors."""


class BadRequest(CourierError):
    """Raised when the request is invalid."""


class AuthenticationError(CourierError):
    """Raised when authentication or authorization fails."""


class ShipmentNotFound(CourierError):
    """Raised when a shipment AWB does not exist."""


class ConflictError(CourierError):
    """Raised when the request conflicts with shipment state."""


class CancellationNotAllowed(ConflictError):
    """Raised when a shipment cannot be cancelled."""


class ValidationFailed(CourierError):
    """Raised when the server rejects field values."""

    def __init__(self, message: str, field_errors=None):
        super().__init__(message)
        self.field_errors = field_errors or {}


class RateLimited(CourierError):
    """Raised when the API rate limit has been exceeded."""

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class ServerError(CourierError):
    """Raised when the courier server encounters an error."""


class UpstreamTimeout(CourierError):
    """Raised when the courier server does not respond in time."""


class UpstreamUnavailable(CourierError):
    """Raised when the courier server cannot be reached."""
