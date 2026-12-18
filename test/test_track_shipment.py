
import json

import responses

from courier_client import FastShipClient, Tracking, ShipmentNotFound


@responses.activate
def test_track_shipment():

    # Arrange: Mock the tracking API response
    responses.add(
        responses.GET,
        "https://api.fastship.example/v1/shipments/FS123456789",
        json={
            "awb": "FS123456789",
            "status": "IN_TRANSIT",
            "events": [
                {
                    "ts": "2026-11-22T09:30:00Z",
                    "location": "Chennai Hub",
                    "note": "Picked up"
                },
                {
                    "ts": "2026-11-22T18:10:00Z",
                    "location": "Bengaluru Hub",
                    "note": "Arrived"
                }
            ]
        },
        status=200
    )

    client = FastShipClient(
        base_url="https://api.fastship.example/v1",
        token="demo-token"
    )

    # Act
    tracking = client.track("FS123456789")

    # Assert
    assert isinstance(tracking, Tracking)
    assert tracking.awb == "FS123456789"
    assert tracking.status == "IN_TRANSIT"
    assert tracking.last_event == "Arrived at Bengaluru Hub"

    print("Tracking successful!")
    print(tracking)

    client.close()


@responses.activate
def test_shipment_not_found():

    # Arrange: Mock a 404 response
    responses.add(
        responses.GET,
        "https://api.fastship.example/v1/shipments/FS000000000",
        status=404
    )

    client = FastShipClient(
        base_url="https://api.fastship.example/v1",
        token="demo-token"
    )

    # Act and Assert
    try:
        client.track("FS000000000")
    except ShipmentNotFound as error:
        print(error)
    else:
        raise AssertionError("Expected ShipmentNotFound")

    client.close()


if __name__ == "__main__":
    test_track_shipment()
    test_shipment_not_found()
