
import responses
import requests

from courier_client import (
    FastShipClient,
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


BASE_URL = "https://api.fastship.example/v1"


def create_client():
    return FastShipClient(
        base_url=BASE_URL,
        token="demo-token",
    )


@responses.activate
def test_bad_request():
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=400,
        json={
            "error": {
                "code": "BAD_REQUEST",
                "message": "Invalid request"
            }
        },
    )

    client = create_client()

    try:
        client.track("FS1")
    except BadRequest as error:
        print("BadRequest:", error)
    else:
        raise AssertionError("Expected BadRequest")

    client.close()


@responses.activate
def test_authentication_error():
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=401,
        json={
            "error": {
                "code": "UNAUTHORIZED",
                "message": "Invalid token"
            }
        },
    )

    client = create_client()

    try:
        client.track("FS1")
    except AuthenticationError as error:
        print("AuthenticationError:", error)
    else:
        raise AssertionError("Expected AuthenticationError")

    client.close()


@responses.activate
def test_shipment_not_found():
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=404,
        json={
            "error": {
                "code": "NOT_FOUND",
                "message": "Shipment not found"
            }
        },
    )

    client = create_client()

    try:
        client.track("FS1")
    except ShipmentNotFound as error:
        print("ShipmentNotFound:", error)
    else:
        raise AssertionError("Expected ShipmentNotFound")

    client.close()


@responses.activate
def test_conflict_error():
    responses.add(
        responses.PUT,
        f"{BASE_URL}/shipments/FS1/address",
        status=409,
        json={
            "error": {
                "code": "CONFLICT",
                "message": "Shipment cannot be updated"
            }
        },
    )

    client = create_client()

    try:
        client.update_address("FS1", "Chennai")
    except ConflictError as error:
        print("ConflictError:", error)
    else:
        raise AssertionError("Expected ConflictError")

    client.close()


@responses.activate
def test_cancellation_not_allowed():
    responses.add(
        responses.DELETE,
        f"{BASE_URL}/shipments/FS1",
        status=409,
        json={
            "error": {
                "code": "ALREADY_PICKED_UP",
                "message": "Shipment already picked up"
            }
        },
    )

    client = create_client()

    try:
        client.cancel("FS1")
    except CancellationNotAllowed as error:
        print("CancellationNotAllowed:", error)
    else:
        raise AssertionError("Expected CancellationNotAllowed")

    client.close()


@responses.activate
def test_validation_failed():
    responses.add(
        responses.POST,
        f"{BASE_URL}/shipments",
        status=422,
        json={
            "error": {
                "code": "VALIDATION_FAILED",
                "message": "Invalid shipment details",
                "fields": {
                    "phone": "must be 10 digits"
                }
            }
        },
    )

    client = create_client()

    try:
        from decimal import Decimal
        from courier_client import ShipmentRequest

        request = ShipmentRequest(
            "ORD-1", "Asha", "123", "600001",
            750, Decimal("499.00")
        )

        client.create_shipment(request, "ORD-1-v1")

    except ValidationFailed as error:
        print("ValidationFailed:", error)
        print("Field errors:", error.field_errors)
    else:
        raise AssertionError("Expected ValidationFailed")

    client.close()


@responses.activate
def test_rate_limited():
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=429,
        headers={"Retry-After": "30"},
        json={
            "error": {
                "code": "RATE_LIMITED",
                "message": "Slow down"
            }
        },
    )

    client = create_client()

    try:
        client.track("FS1")
    except RateLimited as error:
        print("RateLimited:", error)
        print("Retry after:", error.retry_after, "seconds")
    else:
        raise AssertionError("Expected RateLimited")

    client.close()


@responses.activate
def test_server_error_with_invalid_json():
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=503,
        body="This is not valid JSON",
        content_type="application/json",
    )

    client = create_client()

    try:
        client.track("FS1")
    except ServerError as error:
        print("ServerError:", error)
    else:
        raise AssertionError("Expected ServerError")

    client.close()

@responses.activate
def test_upstream_timeout():
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        body=requests.exceptions.Timeout("Request timed out"),
    )

    client = create_client()

    try:
        client.track("FS1")
    except UpstreamTimeout as error:
        print("UpstreamTimeout:", error)
    else:
        raise AssertionError("Expected UpstreamTimeout")

    client.close()


@responses.activate
def test_upstream_unavailable():
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        body=requests.exceptions.ConnectionError("Connection failed"),
    )

    client = create_client()

    try:
        client.track("FS1")
    except UpstreamUnavailable as error:
        print("UpstreamUnavailable:", error)
    else:
        raise AssertionError("Expected UpstreamUnavailable")

    client.close()


if __name__ == "__main__":
    test_bad_request()
    test_authentication_error()
    test_shipment_not_found()
    test_conflict_error()
    test_cancellation_not_allowed()
    test_validation_failed()
    test_rate_limited()
    test_server_error_with_invalid_json()

    print("\nAll manual error-handling checks completed!")
