
import responses

from courier_client import FastShipClient, ShipmentSummary


BASE_URL = "https://api.fastship.example/v1"


@responses.activate
def test_iter_shipments():

    # Mock page 1
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments",
        match=[
            responses.matchers.query_param_matcher({
                "page": "1",
                "page_size": "2",
                "status": "IN_TRANSIT",
            })
        ],
        status=200,
        json={
            "items": [
                {"awb": "FS1", "status": "IN_TRANSIT"},
                {"awb": "FS2", "status": "IN_TRANSIT"},
            ],
            "next_page": 2,
        },
    )

    # Mock page 2
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments",
        match=[
            responses.matchers.query_param_matcher({
                "page": "2",
                "page_size": "2",
                "status": "IN_TRANSIT",
            })
        ],
        status=200,
        json={
            "items": [
                {"awb": "FS3", "status": "IN_TRANSIT"},
            ],
            "next_page": 3,
        },
    )

    # Mock page 3
    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments",
        match=[
            responses.matchers.query_param_matcher({
                "page": "3",
                "page_size": "2",
                "status": "IN_TRANSIT",
            })
        ],
        status=200,
        json={
            "items": [
                {"awb": "FS4", "status": "IN_TRANSIT"},
            ],
            "next_page": None,
        },
    )

    client = FastShipClient(
        base_url=BASE_URL,
        token="demo-token",
    )

    shipments = list(
        client.iter_shipments(
            status="IN_TRANSIT",
            page_size=2,
        )
    )

    # Verify the shipment objects
    assert all(
        isinstance(shipment, ShipmentSummary)
        for shipment in shipments
    )

    # Verify the AWB numbers
    awbs = [shipment.awb for shipment in shipments]

    assert awbs == ["FS1", "FS2", "FS3", "FS4"]

    # Verify that all three pages were requested
    assert len(responses.calls) == 3

    print("Pagination successful!")
    print("AWB numbers:", awbs)

    client.close()


@responses.activate
def test_invalid_page_size():

    client = FastShipClient(
        base_url=BASE_URL,
        token="demo-token",
    )

    try:
        list(client.iter_shipments(page_size=0))

    except ValueError as error:
        print("Invalid page size:", error)

    else:
        raise AssertionError("Expected ValueError")

    client.close()


if __name__ == "__main__":
    test_iter_shipments()
    test_invalid_page_size()

    print("\nAll M8 manual checks completed!")
