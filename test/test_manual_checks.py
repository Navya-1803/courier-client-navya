
import io
import logging
from datetime import date
from decimal import Decimal

import requests
import responses

from courier_client import (
    FastShipClient,
    ShipmentRequest,
    Shipment,
    Tracking,
    ShipmentSummary,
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


BASE_URL = "https://api.fastship.example/v1"

passed = 0
failed = 0


def check(name, condition):
    """Record the result of a manual verification."""

    global passed, failed

    if condition:
        passed += 1
        print(f"PASS: {name}")
    else:
        failed += 1
        print(f"FAIL: {name}")


def create_client():
    return FastShipClient(
        base_url=BASE_URL,
        token="SECRET-DEMO-TOKEN",
    )


# --------------------------------------------------
# 1. Shipment creation
# --------------------------------------------------

@responses.activate
def check_create_shipment():

    responses.add(
        responses.POST,
        f"{BASE_URL}/shipments",
        status=201,
        json={
            "awb": "FS123456789",
            "status": "CREATED",
            "eta": "2026-11-26",
        },
    )

    client = create_client()

    request = ShipmentRequest(
        order_id="ORD-1001",
        consignee="Asha",
        phone="9876543210",
        pincode="600001",
        weight_g=750,
        cod_amount=Decimal("499.00"),
    )

    shipment = client.create_shipment(
        request,
        "ORD-1001-v1",
    )

    check(
        "Shipment creation returns Shipment",
        isinstance(shipment, Shipment),
    )

    check(
        "Shipment AWB is correct",
        shipment.awb == "FS123456789",
    )

    check(
        "Shipment ETA is parsed as date",
        shipment.eta == date(2026, 11, 26),
    )

    check(
        "Shipment request uses Idempotency-Key",
        responses.calls[0].request.headers.get(
            "Idempotency-Key"
        ) == "ORD-1001-v1",
    )

    client.close()


# --------------------------------------------------
# 2. Shipment tracking
# --------------------------------------------------

@responses.activate
def check_tracking():

    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=200,
        json={
            "awb": "FS1",
            "status": "IN_TRANSIT",
            "events": [
                {
                    "ts": "2026-11-22T09:30:00Z",
                    "location": "Chennai Hub",
                    "note": "Picked up",
                },
                {
                    "ts": "2026-11-22T18:10:00Z",
                    "location": "Bengaluru Hub",
                    "note": "Arrived",
                },
            ],
        },
    )

    client = create_client()
    tracking = client.track("FS1")

    check(
        "Tracking returns Tracking object",
        isinstance(tracking, Tracking),
    )

    check(
        "Tracking AWB is correct",
        tracking.awb == "FS1",
    )

    check(
        "Tracking status is correct",
        tracking.status == "IN_TRANSIT",
    )

    check(
        "Latest tracking event is extracted",
        tracking.last_event == "Arrived at Bengaluru Hub",
    )

    client.close()


# --------------------------------------------------
# 3. Update address
# --------------------------------------------------

@responses.activate
def check_update_address():

    responses.add(
        responses.PUT,
        f"{BASE_URL}/shipments/FS1/address",
        status=200,
    )

    client = create_client()

    result = client.update_address(
        "FS1",
        "12 Anna Nagar, Chennai",
    )

    check(
        "Address update returns True",
        result is True,
    )

    check(
        "Address update uses PUT",
        responses.calls[0].request.method == "PUT",
    )

    client.close()


# --------------------------------------------------
# 4. Cancel shipment
# --------------------------------------------------

@responses.activate
def check_cancel():

    responses.add(
        responses.DELETE,
        f"{BASE_URL}/shipments/FS1",
        status=204,
    )

    client = create_client()
    result = client.cancel("FS1")

    check(
        "Cancellation returns True",
        result is True,
    )

    check(
        "Cancellation uses DELETE",
        responses.calls[0].request.method == "DELETE",
    )

    client.close()


# --------------------------------------------------
# 5. Error handling
# --------------------------------------------------

def check_error_status(
    status,
    expected_exception,
    method="GET",
    path="/shipments/FS1",
    body=None,
    headers=None,
):
    """Verify an HTTP status maps to the expected exception."""

    with responses.RequestsMock() as mock:

        mock.add(
            method,
            f"{BASE_URL}{path}",
            status=status,
            json=body,
            headers=headers or {},
        )

        client = create_client()

        try:
            client._request(method, path)

        except expected_exception:
            result = True

        except Exception as error:
            print(
                f"Unexpected exception for HTTP {status}:",
                type(error).__name__,
            )
            result = False

        else:
            result = False

        check(
            f"HTTP {status} maps to {expected_exception.__name__}",
            result,
        )

        client.close()


def check_error_mapping():

    check_error_status(400, BadRequest)

    check_error_status(401, AuthenticationError)

    check_error_status(403, AuthenticationError)

    check_error_status(404, ShipmentNotFound)

    check_error_status(409, ConflictError)

    check_error_status(
        422,
        ValidationFailed,
        method="POST",
        path="/shipments",
        body={
            "error": {
                "message": "Invalid phone",
                "fields": {
                    "phone": "must be 10 digits",
                },
            },
        },
    )

    check_error_status(
        429,
        RateLimited,
        headers={"Retry-After": "30"},
    )

    check_error_status(500, ServerError)

    check_error_status(502, ServerError)

    check_error_status(503, ServerError)

    check_error_status(504, ServerError)


# --------------------------------------------------
# 6. Invalid JSON error response
# --------------------------------------------------

@responses.activate
def check_invalid_error_json():

    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=503,
        body="Not valid JSON",
        content_type="application/json",
    )

    client = create_client()

    try:
        client.track("FS1")

    except ServerError:
        result = True

    except Exception:
        result = False

    else:
        result = False

    check(
        "Invalid error JSON does not crash error handling",
        result,
    )

    client.close()


# --------------------------------------------------
# 7. Retry sequence 503, 503, 200
# --------------------------------------------------

@responses.activate
def check_retry_sequence():

    url = f"{BASE_URL}/shipments/FS1"

    responses.add(responses.GET, url, status=503)
    responses.add(responses.GET, url, status=503)

    responses.add(
        responses.GET,
        url,
        status=200,
        json={"awb": "FS1"},
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.get(url),
        method="GET",
        sleep_function=delays.append,
    )

    check(
        "Retry sequence 503, 503, 200 succeeds",
        response.status_code == 200,
    )

    check(
        "Retry sequence makes three attempts",
        len(responses.calls) == 3,
    )

    check(
        "Retry sequence waits twice",
        len(delays) == 2,
    )

    client.close()


# --------------------------------------------------
# 8. Do not retry 404
# --------------------------------------------------

@responses.activate
def check_no_retry_404():

    url = f"{BASE_URL}/shipments/FS1"

    responses.add(
        responses.GET,
        url,
        status=404,
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.get(url),
        method="GET",
        sleep_function=delays.append,
    )

    check(
        "404 is not retried",
        len(responses.calls) == 1 and not delays,
    )

    client.close()


# --------------------------------------------------
# 9. POST without idempotency key
# --------------------------------------------------

@responses.activate
def check_post_without_key():

    url = f"{BASE_URL}/shipments"

    responses.add(
        responses.POST,
        url,
        status=503,
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.post(url),
        method="POST",
        headers={},
        sleep_function=delays.append,
    )

    check(
        "POST without idempotency key is not retried",
        len(responses.calls) == 1 and not delays,
    )

    client.close()


# --------------------------------------------------
# 10. Retry-After
# --------------------------------------------------

@responses.activate
def check_retry_after():

    url = f"{BASE_URL}/shipments/FS1"

    responses.add(
        responses.GET,
        url,
        status=429,
        headers={"Retry-After": "30"},
    )

    responses.add(
        responses.GET,
        url,
        status=200,
        json={"awb": "FS1"},
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.get(url),
        method="GET",
        sleep_function=delays.append,
    )

    check(
        "Retry-After value is honoured",
        response.status_code == 200 and delays == [30.0],
    )

    client.close()


# --------------------------------------------------
# 11. Timeout and connection error
# --------------------------------------------------

@responses.activate
def check_timeout():

    url = f"{BASE_URL}/shipments/FS1"

    responses.add(
        responses.GET,
        url,
        body=requests.exceptions.Timeout(
            "Request timed out"
        ),
    )

    client = create_client()

    try:
        client.track("FS1")

    except UpstreamTimeout:
        result = True

    except Exception:
        result = False

    else:
        result = False

    check(
        "Timeout maps to UpstreamTimeout",
        result,
    )

    client.close()


@responses.activate
def check_connection_error():

    url = f"{BASE_URL}/shipments/FS1"

    responses.add(
        responses.GET,
        url,
        body=requests.exceptions.ConnectionError(
            "Connection failed"
        ),
    )

    client = create_client()

    try:
        client.track("FS1")

    except UpstreamUnavailable:
        result = True

    except Exception:
        result = False

    else:
        result = False

    check(
        "Connection error maps to UpstreamUnavailable",
        result,
    )

    client.close()


# --------------------------------------------------
# 12. Pagination across three pages
# --------------------------------------------------

@responses.activate
def check_pagination():

    url = f"{BASE_URL}/shipments"

    responses.add(
        responses.GET,
        url,
        status=200,
        json={
            "items": [
                {"awb": "FS1", "status": "IN_TRANSIT"},
                {"awb": "FS2", "status": "IN_TRANSIT"},
            ],
            "next_page": 2,
        },
    )

    responses.add(
        responses.GET,
        url,
        status=200,
        json={
            "items": [
                {"awb": "FS3", "status": "IN_TRANSIT"},
            ],
            "next_page": 3,
        },
    )

    responses.add(
        responses.GET,
        url,
        status=200,
        json={
            "items": [
                {"awb": "FS4", "status": "IN_TRANSIT"},
            ],
            "next_page": None,
        },
    )

    client = create_client()

    shipments = list(
        client.iter_shipments(
            status="IN_TRANSIT",
            page_size=2,
        )
    )

    check(
        "Pagination retrieves all four shipments",
        [item.awb for item in shipments]
        == ["FS1", "FS2", "FS3", "FS4"],
    )

    check(
        "Pagination requests three pages",
        len(responses.calls) == 3,
    )

    check(
        "Pagination returns ShipmentSummary objects",
        all(
            isinstance(item, ShipmentSummary)
            for item in shipments
        ),
    )

    client.close()


# --------------------------------------------------
# 13. Token must not appear in logs
# --------------------------------------------------

@responses.activate
def check_token_not_logged():

    url = f"{BASE_URL}/shipments/FS1"

    responses.add(
        responses.GET,
        url,
        status=200,
        json={
            "awb": "FS1",
            "status": "IN_TRANSIT",
            "events": [
                {
                    "ts": "2026-11-22T18:10:00Z",
                    "location": "Bengaluru Hub",
                    "note": "Arrived",
                },
            ],
        },
    )

    log_stream = io.StringIO()

    handler = logging.StreamHandler(log_stream)

    logger = logging.getLogger("courier_client")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    client = create_client()

    client.track("FS1")

    log_output = log_stream.getvalue()

    logger.removeHandler(handler)
    handler.close()

    check(
        "Authentication token never appears in logs",
        "SECRET-DEMO-TOKEN" not in log_output,
    )

    check(
        "Request ID appears in logs",
        "request_id=" in log_output,
    )

    check(
        "HTTP method appears in logs",
        "method=GET" in log_output,
    )

    check(
        "Request duration appears in logs",
        "duration_ms=" in log_output,
    )

    client.close()


# --------------------------------------------------
# Run all manual verification checks
# --------------------------------------------------

if __name__ == "__main__":

    print("\nStarting M10 manual verification...\n")

    check_create_shipment()
    check_tracking()
    check_update_address()
    check_cancel()

    check_error_mapping()
    check_invalid_error_json()

    check_retry_sequence()
    check_no_retry_404()
    check_post_without_key()
    check_retry_after()

    check_timeout()
    check_connection_error()

    check_pagination()
    check_token_not_logged()

    print("\n--------------------------------")
    print("M10 VERIFICATION SUMMARY")
    print("--------------------------------")

    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", passed + failed)

    if failed:
        print("\nSome checks failed. Review the output.")
        raise SystemExit(1)

    print("\nAll manual verification checks passed!")
