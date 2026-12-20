
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable

import requests


MAX_ATTEMPTS = 3

RETRYABLE_STATUS_CODES = {
    429,
    502,
    503,
    504,
}

RETRYABLE_METHODS = {
    "GET",
    "PUT",
    "DELETE",
}


def calculate_delay(attempt: int) -> float:
    """
    Calculate exponential backoff delay with up to 20% jitter.

    Attempt 1: 0.5 seconds
    Attempt 2: 1.0 seconds
    """

    base_delay = 0.5 * (2 ** (attempt - 1))

    jitter = random.uniform(
        -0.2 * base_delay,
        0.2 * base_delay,
    )

    return base_delay + jitter


def get_retry_after(response: requests.Response) -> float | None:
    """
    Read the Retry-After header.

    Supports both seconds and HTTP-date formats.
    """

    value = response.headers.get("Retry-After")

    if not value:
        return None

    try:
        return max(0.0, float(value))
    except ValueError:
        pass

    try:
        retry_time = parsedate_to_datetime(value)

        if retry_time.tzinfo is None:
            retry_time = retry_time.replace(tzinfo=timezone.utc)

        current_time = datetime.now(timezone.utc)

        return max(
            0.0,
            (retry_time - current_time).total_seconds(),
        )

    except (TypeError, ValueError, OverflowError):
        return None


def is_retryable_method(
    method: str,
    headers: dict | None = None,
) -> bool:
    """
    Check whether an HTTP method can safely be retried.

    POST is retryable only when Idempotency-Key is present.
    """

    method = method.upper()

    if method in RETRYABLE_METHODS:
        return True

    if method == "POST":
        headers = headers or {}

        return any(
            key.lower() == "idempotency-key"
            for key in headers
        )

    return False


def execute_with_retry(
    request_function: Callable,
    method: str,
    headers: dict | None = None,
    sleep_function: Callable = time.sleep,
) -> requests.Response:
    """
    Execute an HTTP request with retry and exponential backoff.

    Maximum attempts: 3
    """

    method = method.upper()

    retry_allowed = is_retryable_method(
        method,
        headers,
    )

    for attempt in range(1, MAX_ATTEMPTS + 1):

        try:
            response = request_function()

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
        ):

            if not retry_allowed or attempt == MAX_ATTEMPTS:
                raise

            delay = calculate_delay(attempt)

            print(
                f"Attempt {attempt}: request failed. "
                f"Waiting {delay:.2f} seconds."
            )

            sleep_function(delay)
            continue

        status = response.status_code

        if (
            status not in RETRYABLE_STATUS_CODES
            or not retry_allowed
            or attempt == MAX_ATTEMPTS
        ):
            return response

        retry_after = (
            get_retry_after(response)
            if status == 429
            else None
        )

        delay = (
            retry_after
            if retry_after is not None
            else calculate_delay(attempt)
        )

        print(
            f"Attempt {attempt}: HTTP {status}. "
            f"Waiting {delay:.2f} seconds."
        )

        sleep_function(delay)

    raise RuntimeError("Unexpected retry execution state")
