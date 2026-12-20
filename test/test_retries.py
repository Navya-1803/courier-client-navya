
import responses

from courier_client import FastShipClient
from courier_client.retry import execute_with_retry


BASE_URL = "https://api.fastship.example/v1"


def create_client():
    return FastShipClient(
        base_url=BASE_URL,
        token="demo-token",
    )


@responses.activate
def test_retry_503_503_200():

    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=503,
    )

    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=503,
    )

    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=200,
        json={"awb": "FS1", "status": "IN_TRANSIT", "events": []},
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.get(
            f"{BASE_URL}/shipments/FS1",
            timeout=client.timeout,
        ),
        method="GET",
        sleep_function=delays.append,
    )

    assert response.status_code == 200
    assert len(responses.calls) == 3
    assert len(delays) == 2

    print("503, 503, 200 retry sequence successful")
    print("Recorded delays:", delays)

    client.close()


@responses.activate
def test_no_retry_on_404():

    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=404,
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.get(
            f"{BASE_URL}/shipments/FS1",
            timeout=client.timeout,
        ),
        method="GET",
        sleep_function=delays.append,
    )

    assert response.status_code == 404
    assert len(responses.calls) == 1
    assert len(delays) == 0

    print("404 was not retried")

    client.close()


@responses.activate
def test_post_without_idempotency_key_not_retried():

    responses.add(
        responses.POST,
        f"{BASE_URL}/shipments",
        status=503,
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.post(
            f"{BASE_URL}/shipments",
            json={"order_id": "ORD-1"},
            timeout=client.timeout,
        ),
        method="POST",
        headers={},
        sleep_function=delays.append,
    )

    assert response.status_code == 503
    assert len(responses.calls) == 1
    assert len(delays) == 0

    print("POST without Idempotency-Key was not retried")

    client.close()


@responses.activate
def test_post_with_idempotency_key_is_retried():

    responses.add(
        responses.POST,
        f"{BASE_URL}/shipments",
        status=503,
    )

    responses.add(
        responses.POST,
        f"{BASE_URL}/shipments",
        status=201,
        json={
            "awb": "FS123",
            "status": "CREATED",
            "eta": "2026-11-26",
        },
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.post(
            f"{BASE_URL}/shipments",
            json={"order_id": "ORD-1"},
            headers={"Idempotency-Key": "ORD-1-v1"},
            timeout=client.timeout,
        ),
        method="POST",
        headers={"Idempotency-Key": "ORD-1-v1"},
        sleep_function=delays.append,
    )

    assert response.status_code == 201
    assert len(responses.calls) == 2
    assert len(delays) == 1

    print("POST with Idempotency-Key was retried")

    client.close()


@responses.activate
def test_retry_after_header():

    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=429,
        headers={"Retry-After": "30"},
    )

    responses.add(
        responses.GET,
        f"{BASE_URL}/shipments/FS1",
        status=200,
        json={"awb": "FS1", "status": "IN_TRANSIT", "events": []},
    )

    client = create_client()
    delays = []

    response = execute_with_retry(
        request_function=lambda: client.session.get(
            f"{BASE_URL}/shipments/FS1",
            timeout=client.timeout,
        ),
        method="GET",
        sleep_function=delays.append,
    )

    assert response.status_code == 200
    assert len(responses.calls) == 2
    assert delays == [30.0]

    print("Retry-After header honoured")
    print("Recorded delay:", delays[0], "seconds")

    client.close()


if __name__ == "__main__":
    test_retry_503_503_200()
    test_no_retry_on_404()
    test_post_without_idempotency_key_not_retried()
    test_post_with_idempotency_key_is_retried()
    test_retry_after_header()

    print("\nAll M7 retry checks completed successfully!")
