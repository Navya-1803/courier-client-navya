
import os
from typing import Any

import requests

from datetime import date

from courier_client.models import Shipment, ShipmentRequest, Tracking
from courier_client.errors import (
    BadRequest,
    AuthenticationError,
    CourierError,
    ShipmentNotFound,
    ConflictError,
    CancellationNotAllowed,
    ValidationFailed,
    RateLimited,
    ServerError,
    UpstreamTimeout,
    UpstreamUnavailable,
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

        payload = {
            "order_id": request.order_id,
            "consignee": request.consignee,
            "phone": request.phone,
            "pincode": request.pincode,
            "weight_g": request.weight_g,
            "cod_amount": format(request.cod_amount, ".2f"),
        }

        response = self._request(
            "POST",
            "/shipments",
            json=payload,
            headers={"Idempotency-Key": idempotency_key},
        )

        if response.status_code != 201:
            raise CourierError(
                f"Expected HTTP 201, received {response.status_code}"
            )

        data = response.json()

        return Shipment(
            awb=data["awb"],
            status=data["status"],
            eta=date.fromisoformat(data["eta"]),
        )



    def track(self, awb: str) -> Tracking:

        try:
            response = self._request(
                "GET",
                f"/shipments/{awb}",
            )
        except ShipmentNotFound as error:
            raise ShipmentNotFound(
                f"AWB {awb} not found"
            ) from error

        data = response.json()

        latest_event = data["events"][-1]

        last_event = (
            f"{latest_event['note']} at "
            f"{latest_event['location']}"
        )

        return Tracking(
            awb=data["awb"],
            status=data["status"],
            last_event=last_event,
        )


    def update_address(self, awb: str, address: str) -> bool:

        response = self._request(
            "PUT",
            f"/shipments/{awb}/address",
            json={"address": address},
        )

        if response.status_code != 200:
            raise CourierError(
                f"Expected HTTP 200, received {response.status_code}"
            )

        return True

    
    def cancel(self, awb: str) -> bool:

        try:
            response = self._request(
                "DELETE",
                f"/shipments/{awb}",
            )

        except ConflictError as error:
            raise CancellationNotAllowed(
                str(error)
            ) from error

        if response.status_code != 204:
            raise CourierError(
                f"Expected HTTP 204, received {response.status_code}"
            )

        return True


    def _request(self, method: str, path: str, **kwargs):
        """
        Send an HTTP request and convert HTTP errors
        into courier-specific exceptions.
        """

        try:
            response = self.session.request(
                method,
                f"{self.base_url}{path}",
                timeout=self.timeout,
                **kwargs,
            )

        except requests.exceptions.Timeout as error:
            raise UpstreamTimeout(
                "Courier server request timed out"
            ) from error

        except requests.exceptions.ConnectionError as error:
            raise UpstreamUnavailable(
                "Courier server is unavailable"
            ) from error

        status = response.status_code

        if status < 400:
            return response

        # Safely read the server's error response.
        try:
            error_data = response.json()
        except (ValueError, requests.exceptions.JSONDecodeError):
            error_data = {}

        error_info = error_data.get("error", {})
        message = error_info.get(
            "message",
            f"Courier API returned HTTP {status}"
        )

        if status == 400:
            raise BadRequest(message)

        if status in (401, 403):
            raise AuthenticationError(message)

        if status == 404:
            raise ShipmentNotFound(message)

        if status == 409:
            raise ConflictError(message)

        if status == 422:
            raise ValidationFailed(
                message,
                field_errors=error_info.get("fields", {})
            )

        if status == 429:
            retry_after = response.headers.get("Retry-After")

            try:
                retry_after = (
                    float(retry_after) if retry_after is not None else None
                )
            except ValueError:
                retry_after = None

            raise RateLimited(message, retry_after)

        if status in (500, 502, 503, 504):
            raise ServerError(message)

        raise CourierError(message)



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