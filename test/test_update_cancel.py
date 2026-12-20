
import responses

from courier_client import (
    FastShipClient,
    CancellationNotAllowed,
)


BASE_URL = "https://api.fastship.example/v1"


@responses.activate
def test_update_address():

    # Arrange: Mock successful PUT response
    responses.add(
        responses.PUT,
        f"{BASE_URL}/shipments/FS123456789/address",
        status=200,
    )

    client = FastShipClient(
        base_url=BASE_URL,
        token="demo-token"
    )

    # Act
    result = client.update_address(
        "FS123456789",
        "12 Anna Nagar, Chennai, 600040"
    )

    # Assert
    assert result is True

    print("Address updated successfully!")

    client.close()


@responses.activate
def test_cancel_shipment():

    # Arrange: Mock successful DELETE response
    responses.add(
        responses.DELETE,
        f"{BASE_URL}/shipments/FS123456789",
        status=204,
    )

    client = FastShipClient(
        base_url=BASE_URL,
        token="demo-token"
    )

    # Act
    result = client.cancel("FS123456789")

    # Assert
    assert result is True

    print("Shipment cancelled successfully!")

    client.close()


@responses.activate
def test_cancellation_not_allowed():

    # Arrange: Mock HTTP 409 response
    responses.add(
        responses.DELETE,
        f"{BASE_URL}/shipments/FS555555555",
        status=409,
        json={
            "error": {
                "code": "ALREADY_PICKED_UP",
                "message": "Shipment already picked up"
            }
        }
    )

    client = FastShipClient(
        base_url=BASE_URL,
        token="demo-token"
    )

    # Act and Assert
    try:
        client.cancel("FS555555555")

    except CancellationNotAllowed as error:
        print(type(error).__name__ + ":", error)

    else:
        raise AssertionError(
            "Expected CancellationNotAllowed"
        )

    client.close()


if __name__ == "__main__":
    test_update_address()
    test_cancel_shipment()
    test_cancellation_not_allowed()
