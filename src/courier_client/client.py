
import os
import logging
import time
import uuid

from datetime import date
from typing import Any, Iterator

import requests

from courier_client.models import (
    Shipment,
    ShipmentRequest,
    Tracking,
    ShipmentSummary,
)

from courier_client.errors import (
    CourierError,
    BadRequest,
    AuthenticationError,
    ShipmentNotFound,
    ConflictError,
    CancellationNotAllowed,
    ValidationFailed,
    RateLimited,
    ServerError,
    UpstreamTimeout,
    UpstreamUnavailable,
)

from courier_client.retry import execute_with_retry


DEFAULT_BASE_URL = "https://api.fastship.example/v1"
DEFAULT_TIMEOUT = (3.05, 10)
DEFAULT_USER_AGENT = "courier-client/0.1.0"

logger = logging.getLogger("courier_client")


class FastShipClient:
    """Client for interacting with the FastShip courier API."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        token: str | None = None,
        timeout: tuple[float, float] = DEFAULT_TIMEOUT,
    ):

        if not base_url:
            raise ValueError("Base URL cannot be empty")

        if token is None:
            token = os.getenv("FASTSHIP_TOKEN")

        if not token:
            raise ValueError("FASTSHIP_TOKEN is required")

        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        self.session = requests.Session()

        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": DEFAULT_USER_AGENT,
        })

    @classmethod
    def from_env(cls):
        """Create a client using environment configuration."""
        return cls()

    def get_safe_headers(self) -> dict[str, str]:
        """Return headers with authentication token masked."""

        headers = dict(self.session.headers)

        if "Authorization" in headers:
            headers["Authorization"] = "Bearer ********"

        return headers

    def close(self):
        """Close the HTTP session."""
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def __repr__(self):
        return (
            f"FastShipClient("
            f"base_url={self.base_url!r}, "
            f"timeout={self.timeout!r})"
        )

    def _request(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> requests.Response:
        """
        Send an HTTP request with retry, logging and error handling.
        """

        method = method.upper()
        request_id = str(uuid.uuid4())

        request_headers = kwargs.get("headers", {})

        def send_request():
            start_time = time.perf_counter()

            try:
                response = self.session.request(
                    method,
                    f"{self.base_url}{path}",
                    timeout=self.timeout,
                    **kwargs,
                )

                duration_ms = (
                    time.perf_counter() - start_time
                ) * 1000

                logger.info(
                    "request_id=%s method=%s path=%s "
                    "status=%s duration_ms=%.2f",
                    request_id,
                    method,
                    path,
                    response.status_code,
                    duration_ms,
                )

                return response

            except requests.exceptions.RequestException as error:

                duration_ms = (
                    time.perf_counter() - start_time
                ) * 1000

                logger.warning(
                    "request_id=%s method=%s path=%s "
                    "status=NETWORK_ERROR duration_ms=%.2f error=%s",
                    request_id,
                    method,
                    path,
                    duration_ms,
                    type(error).__name__,
                )

                raise

        try:
            response = execute_with_retry(
                request_function=send_request,
                method=method,
                headers=request_headers,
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

        try:
            error_data = response.json()
        except ValueError:
            error_data = {}

        if not isinstance(error_data, dict):
            error_data = {}

        error_info = error_data.get("error", {})

        if not isinstance(error_info, dict):
            error_info = {}

        message = error_info.get(
            "message",
            f"Courier API returned HTTP {status}",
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
                field_errors=error_info.get("fields", {}),
            )

        if status == 429:
            retry_after = response.headers.get("Retry-After")

            try:
                retry_after = (
                    float(retry_after)
                    if retry_after is not None
                    else None
                )
            except ValueError:
                retry_after = None

            raise RateLimited(message, retry_after)

        if status in (500, 502, 503, 504):
            raise ServerError(message)

        raise CourierError(message)

    def create_shipment(
        self,
        request: ShipmentRequest,
        idempotency_key: str,
    ) -> Shipment:
        """Create a shipment using the FastShip API."""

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
        """Retrieve tracking information for a shipment."""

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

    def update_address(
        self,
        awb: str,
        address: str,
    ) -> bool:
        """Update the delivery address of a shipment."""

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
        """Cancel an existing shipment."""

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

    def iter_shipments(
        self,
        status: str | None = None,
        page_size: int = 100,
    ) -> Iterator[ShipmentSummary]:
        """Iterate through shipments page by page."""

        if page_size <= 0:
            raise ValueError(
                "page_size must be greater than zero"
            )

        page = 1

        while page is not None:

            params = {
                "page": page,
                "page_size": page_size,
            }

            if status is not None:
                params["status"] = status

            response = self._request(
                "GET",
                "/shipments",
                params=params,
            )

            data = response.json()

            for item in data["items"]:
                yield ShipmentSummary(
                    awb=item["awb"],
                    status=item["status"],
                )

            page = data.get("next_page")
