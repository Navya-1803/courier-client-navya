# Courier Client – FastShip Integration

A Python client library for integrating a marketplace application with the FastShip courier partner API. The project focuses on building a reusable and reliable HTTP client with authentication, typed data models, shipment creation, tracking, updates, cancellation, retries, and error handling.

## Project Overview

The marketplace uses FastShip to manage parcel deliveries. This project develops a reusable Python package named `courier_client` so that different application modules can communicate with the courier API through a single client.

### Technology Stack

- **Language:** Python 3.14
- **HTTP Library:** Requests
- **Data Models:** Python Dataclasses
- **Date Handling:** datetime
- **Package Structure:** src layout
- **Version Control:** Git and GitHub

## Project Structure

```text
courier-client-navya/
│
├── src/
│   └── courier_client/
│       ├── __init__.py
│       ├── client.py
│       └── models.py
│
├── .gitignore
├── README.md
├── pyproject.toml
└── requirements-dev.txt
```

Additional modules will be introduced as the project progresses.

## FastShip API Contract

**Base URL:**

```text
https://api.fastship.example/v1
```

All request and response bodies use JSON. Every API request requires Bearer token authentication.

| Method | Endpoint | Purpose | Success |
|---|---|---|---|
| POST | `/shipments` | Create a shipment | 201 |
| GET | `/shipments/{awb}` | Track a shipment | 200 |
| GET | `/shipments` | List shipments | 200 |
| PUT | `/shipments/{awb}/address` | Update delivery address | 200 |
| DELETE | `/shipments/{awb}` | Cancel a shipment | 204 |

**Note:** The FastShip URL is a placeholder provided for this project. It is not a live API endpoint.

## Milestone Progress

### M1 – Explore HTTP with Plain Requests

**Objective:** Understand HTTP requests, response status codes, headers, JSON and timeouts using the public HTTPBin service.

**Concepts covered:**
- HTTP GET and POST methods.
- HTTP response status codes.
- Request and response headers.
- Sending JSON request bodies.
- Reading JSON responses.
- Setting request timeouts.

**Outcome:** Explored HTTP communication and learned to inspect response status codes, headers and response bodies.

### M2 – Authenticated Session Client

**Objective:** Implement a reusable `FastShipClient` with authentication and session management.

**Implementation:**
- Created the `FastShipClient` class.
- Configured a reusable `requests.Session`.
- Added default Authorization, Accept and User-Agent headers.
- Implemented Bearer token authentication.
- Read authentication tokens from the `FASTSHIP_TOKEN` environment variable.
- Implemented `from_env()` for environment-based client initialization.
- Configured default connect and read timeouts.
- Added safe header masking to protect authentication tokens.
- Implemented session cleanup and context manager support.

**Outcome:** Created a reusable authenticated HTTP client with centralized configuration and secure token handling.

### M3 – Create a Shipment

**Objective:** Implement shipment creation using an HTTP POST request with a JSON payload and an idempotency key.

**Implementation:**
- Added the `ShipmentRequest` dataclass to represent shipment creation details.
- Added the `Shipment` dataclass to represent the created shipment.
- Implemented the `create_shipment()` method in `FastShipClient`.
- Configured the POST request to `/shipments`.
- Added the `Idempotency-Key` request header.
- Serialized shipment details into a JSON payload.
- Handled the expected HTTP 201 response.
- Converted the JSON response into a typed `Shipment` object.
- Parsed the ETA string into a Python `date` object.
- Exported the new models through the package's `__init__.py`.

**Sample Shipment Request:**

```python
from decimal import Decimal
from courier_client import FastShipClient, ShipmentRequest

client = FastShipClient.from_env()

request = ShipmentRequest(
    order_id="ORD-1001",
    consignee="Asha",
    phone="9876543210",
    pincode="600001",
    weight_g=750,
    cod_amount=Decimal("499.00"),
)

# Create a shipment when a working API endpoint is available.
# shipment = client.create_shipment(
#     request,
#     idempotency_key="ORD-1001-v1",
# )

client.close()
```

**Expected API Request:**

```http
POST /v1/shipments
Authorization: Bearer ********
Idempotency-Key: ORD-1001-v1
Content-Type: application/json
```

```json
{
  "order_id": "ORD-1001",
  "consignee": "Asha",
  "phone": "9876543210",
  "pincode": "600001",
  "weight_g": 750,
  "cod_amount": "499.00"
}
```

**Expected API Response (201):**

```json
{
  "awb": "FS123456789",
  "status": "CREATED",
  "eta": "2026-11-26"
}
```

**Expected Python Output:**

```python
Shipment(
    awb="FS123456789",
    status="CREATED",
    eta=datetime.date(2026, 11, 26)
)

```


## M4 – Track a Shipment

Implemented shipment tracking using the FastShip GET endpoint.

### Endpoint

GET `/shipments/{awb}`

### Features

- Retrieves shipment tracking information using an AWB number.
- Parses the JSON response.
- Converts tracking information into a Tracking dataclass.
- Extracts the latest tracking event.
- Raises ShipmentNotFound when the API returns HTTP 404.

### Example

```python
tracking = client.track("FS123456789")
print(tracking)
```

Expected output:

```text
Tracking(
    awb='FS123456789',
    status='IN_TRANSIT',
    last_event='Arrived at Bengaluru Hub'
)
```


## M5 – Update and Cancel Shipments

Implemented shipment address updates and shipment cancellation.

### Features

- Update a shipment's delivery address using HTTP PUT.
- Cancel a shipment using HTTP DELETE.
- Handle HTTP 204 responses with empty bodies.
- Raise CancellationNotAllowed when cancellation is rejected with HTTP 409.

### Update Address

```python
client.update_address(
    "FS123456789",
    "12 Anna Nagar, Chennai, 600040"
)
```

### Cancel Shipment

```python
client.cancel("FS123456789")
```

Successful cancellation returns:

```text
True
```

If the shipment has already been picked up:

```text
CancellationNotAllowed: Shipment already picked up
```

## M6 – Centralized HTTP Error Handling

Implemented centralized HTTP response handling using the `_request()` method.

### Features

- Centralized HTTP requests and response checking.
- Custom exception hierarchy derived from CourierError.
- HTTP status code mapping to meaningful exceptions.
- Handles 400, 401, 403, 404, 409, 422, 429, 500, 502, 503 and 504.
- Extracts validation field errors.
- Reads Retry-After from HTTP 429 responses.
- Converts connection and timeout failures into custom exceptions.
- Safely handles invalid JSON in server error responses.

### Exception Classes

| HTTP outcome | Exception |
|---|---|
| 400 | BadRequest |
| 401, 403 | AuthenticationError |
| 404 | ShipmentNotFound |
| 409 | ConflictError |
| 422 | ValidationFailed |
| 429 | RateLimited |
| 500, 502, 503, 504 | ServerError |
| Timeout | UpstreamTimeout |
| Connection error | UpstreamUnavailable |

All exceptions inherit from CourierError.


## M7 – Timeouts and Retries with Exponential Backoff

Implemented automatic retry handling for temporary courier API failures.

### Features

- Maximum of 3 attempts per request.
- Exponential backoff with 0.5 and 1.0 second base delays.
- Random jitter of up to 20%.
- Retries HTTP 429, 502, 503 and 504 responses.
- Retries connection errors and request timeouts.
- Respects the Retry-After response header.
- GET, PUT and DELETE requests can be retried.
- POST requests are retried only when an Idempotency-Key is provided.
- Does not retry other 4xx responses.
- Sleep function can be injected for faster manual verification.

### Retry Example

```text
Attempt 1: GET /shipments/FS123456789 -> 503
Waiting approximately 0.5 seconds

Attempt 2: GET /shipments/FS123456789 -> 503
Waiting approximately 1.0 seconds

Attempt 3: GET /shipments/FS123456789 -> 200
```


## M8 – Shipment Pagination

Implemented lazy shipment pagination using a Python generator.

### Features

- Implemented `iter_shipments(status=None, page_size=100)`.
- Retrieves shipment records page by page.
- Supports optional shipment status filtering.
- Follows the `next_page` value returned by the API.
- Stops when `next_page` is null.
- Converts shipment records into ShipmentSummary dataclasses.
- Validates that page_size is greater than zero.
- Uses lazy iteration to avoid loading every shipment into memory.

### Example

```python
for shipment in client.iter_shipments(
    status="IN_TRANSIT",
    page_size=2
):
    print(shipment.awb)
```

### Expected Output

```text
FS1
FS2
FS3
```

## M9 – Command-Line Tool and Logging

Implemented a command-line interface for the FastShip Courier Client using Python argparse.

### CLI Commands

**Track a shipment**

```powershell
courier track FS123456789
```

**Cancel a shipment**

```powershell
courier cancel FS123456789
```

**List shipments**

```powershell
courier list --status IN_TRANSIT
```

### Features

- Implemented CLI using argparse.
- Added track, cancel and list commands.
- Reads authentication token from FASTSHIP_TOKEN.
- Returns exit code 0 on success.
- Returns exit code 1 on courier errors.
- Returns exit code 2 for invalid command usage.
- Added request logging with method, path, HTTP status,
  duration in milliseconds and request ID.
- Prevents authentication tokens and full phone numbers
  from appearing in request logs.

### Logging Example

```text
INFO courier_client:
request_id=... method=GET path=/shipments/FS123456789
status=200 duration_ms=125.40
```

## M10 – Final Verification

Completed manual verification of the Courier Partner Integration Client using the responses library.

### Verification Coverage

- Shipment creation and response parsing.
- Shipment tracking and latest event extraction.
- Address updates.
- Shipment cancellation.
- HTTP error status mapping.
- Invalid JSON error handling.
- Timeout and connection error handling.
- Retry sequence: 503 → 503 → 200.
- No retry on HTTP 404.
- Safe POST retry rules.
- Retry-After header handling.
- Pagination across multiple pages.
- Request logging and authentication token protection.

### Verification Approach

Used the Python responses library to mock HTTP responses without connecting to a real courier API.

Sleep functions were injected into retry verification to avoid unnecessary waiting.

### Project Status

All ten milestones of Project 1 have been implemented:

1. Explore HTTP with requests.
2. Authenticated session client.
3. Create shipment.
4. Track shipment.
5. Update and cancel shipment.
6. Centralized error handling.
7. Timeouts and retries.
8. Pagination.
9. Command-line tool and logging.
10. Final verification.


## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Navya-1803/courier-client-navya.git
cd courier-client-navya
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate the Virtual Environment

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Install the Project

```bash
pip install -e .
```

### 5. Configure Environment Variables

Set the FastShip token in PowerShell:

```powershell
$env:FASTSHIP_TOKEN = "your-demo-token"
```

Optionally configure the base URL:

```powershell
$env:FASTSHIP_BASE_URL = "https://api.fastship.example/v1"
```

Never commit actual API tokens or other secrets to GitHub.

## Git Branching and Commit Conventions

Each milestone is developed in a separate feature branch.

**Branch naming convention:**

```text
feature/m<number>-<slug>
```

**Example branches:**

```text
feature/m01-explore-http
feature/m02-authenticated-client
feature/m03-create-shipment
```

**Commit message convention:**

```text
feat(m03): implement shipment creation
```

Each milestone should have its own pull request, reviewed and merged into `main`.

## Current Project Status

| Milestone | Feature | Status |
|---|---|---|
| M1 | Explore HTTP with Requests | Completed |
| M2 | Authenticated Session Client | Completed |
| M3 | Create a Shipment | Implemented |
| M4 | Track a Shipment | Pending |
| M5 | Update and Cancel Shipment | Pending |
| M6 | Exception Handling | Pending |
| M7 | Retry Mechanism | Pending |
| M8 | Pagination | Pending |
| M9 | CLI and Logging | Pending |
| M10 | Project Finalization | Pending |

## Future Enhancements

The upcoming milestones will extend the client with:

- Shipment tracking and event parsing.
- Address updates and shipment cancellation.
- Custom exception handling.
- Automatic retries with exponential backoff.
- Paginated shipment listing.
- Command-line interface.
- Logging and final package improvements.

---

**Repository:** [courier-client-navya](https://github.com/Navya-1803/courier-client-navya)

**Current milestone:** M3 – Create a Shipment