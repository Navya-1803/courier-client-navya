
import os
from typing import Any

import requests

from datetime import date

from courier_client.models import Shipment, ShipmentRequest, Tracking
from courier_client.errors import (
    ShipmentNotFound,
    CancellationNotAllowed,
)


DEFAULT_BASE_URL = "https://api.fastship.example/v1"
DEFAULT_TIMEOUT = (3.05, 10)
DEFAULT_USER_AGENT = "courier-client/0.1.0"


class FastShipClient:
    """
    HTTP client for communicating with the FastShip courier API.

    Manages a reusable requests.Session, authentication headers,
    and default timeout configuration.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        token: str | None = None,
        timeout: tuple[float, float] = DEFAULT_TIMEOUT,
    ) -> None:
        if not base_url.strip():
            raise ValueError("Base URL cannot be empty.")

        if not timeout or len(timeout) != 2:
            raise ValueError("Timeout must contain connect and read values.")

        if timeout[0] <= 0 or timeout[1] <= 0:
            raise ValueError("Timeout values must be greater than zero.")

        resolved_token = token or os.getenv("FASTSHIP_TOKEN")

        if not resolved_token:
            raise ValueError(
                "API token is missing. Provide a token or set FASTSHIP_TOKEN."
            )

        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        self.session = requests.Session()

        self.session.headers.update(
            {
                "Authorization": f"Bearer {resolved_token}",
                "Accept": "application/json",
                "User-Agent": DEFAULT_USER_AGENT,
            }
        )

    
    def create_shipment(
        self,
        request: ShipmentRequest,
        idempotency_key: str,
    ) -> Shipment:
        """
        Create a shipment using the FastShip API.
        """

        payload = {
            "order_id": request.order_id,
            "consignee": request.consignee,
            "phone": request.phone,
            "pincode": request.pincode,
            "weight_g": request.weight_g,
            "cod_amount": format(request.cod_amount, ".2f"),
        }

        response = self.session.post(
            f"{self.base_url}/shipments",
            json=payload,
            headers={
                "Idempotency-Key": idempotency_key,
            },
            timeout=self.timeout,
        )

        response.raise_for_status()

        if response.status_code != 201:
            raise RuntimeError(
                f"Expected HTTP 201, received {response.status_code}"
            )

        data = response.json()

        shipment = Shipment(
            awb=data["awb"],
            status=data["status"],
            eta=date.fromisoformat(data["eta"]),
        )

        return shipment



    def track(self, awb: str) -> Tracking:
        """
        Retrieve tracking information for a shipment.
        """

        response = self.session.get(
            f"{self.base_url}/shipments/{awb}",
            timeout=self.timeout,
        )

        if response.status_code == 404:
            raise ShipmentNotFound(f"AWB {awb} not found")

        response.raise_for_status()

        data = response.json()

        events = data["events"]
        latest_event = events[-1]

        last_event = (
            f"{latest_event['note']} at {latest_event['location']}"
        )

        return Tracking(
            awb=data["awb"],
            status=data["status"],
            last_event=last_event,
        )


    def update_address(self, awb: str, address: str) -> bool:
        """
        Update the delivery address of a shipment.
        """

        response = self.session.put(
            f"{self.base_url}/shipments/{awb}/address",
            json={"address": address},
            timeout=self.timeout,
        )

        response.raise_for_status()

        if response.status_code != 200:
            raise RuntimeError(
                f"Expected HTTP 200, received {response.status_code}"
            )

        return True

    
    def cancel(self, awb: str) -> bool:
        """
        Cancel an existing shipment.
        """

        response = self.session.delete(
            f"{self.base_url}/shipments/{awb}",
            timeout=self.timeout,
        )

        if response.status_code == 409:
            raise CancellationNotAllowed(
                "Shipment already picked up"
            )

        response.raise_for_status()

        if response.status_code != 204:
            raise RuntimeError(
                f"Expected HTTP 204, received {response.status_code}"
            )

        return True


    @classmethod
    def from_env(cls) -> "FastShipClient":
        """
        Create a client using configuration from environment variables.
        """
        token = os.getenv("FASTSHIP_TOKEN")

        if not token:
            raise ValueError(
                "FASTSHIP_TOKEN environment variable is not configured."
            )

        base_url = os.getenv("FASTSHIP_BASE_URL", DEFAULT_BASE_URL)

        return cls(
            base_url=base_url,
            token=token,
        )

    def get_safe_headers(self) -> dict[str, Any]:
        """
        Return session headers with the authentication token masked.
        """
        headers = dict(self.session.headers)
        headers["Authorization"] = "Bearer ********"

        return headers

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self.session.close()

    def __enter__(self) -> "FastShipClient":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: Any,
    ) -> None:
        self.close()

    def __repr__(self) -> str:
        return (
            f"FastShipClient(base_url={self.base_url!r}, "
            f"timeout={self.timeout!r}, token='********')"
        )
