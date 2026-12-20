
class ShipmentNotFound(Exception):
    """Raised when a shipment AWB does not exist."""


class CancellationNotAllowed(Exception):
    """Raised when a shipment cannot be cancelled."""
