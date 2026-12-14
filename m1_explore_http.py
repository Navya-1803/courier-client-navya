
import requests


# 1. Explore HTTP status codes
response = requests.get(
    "https://httpbin.org/status/404",
    timeout=5
)

print(response.status_code, response.ok)


# 2. Explore HTTP headers
headers_response = requests.get(
    "https://httpbin.org/headers",
    headers={
        "X-Client": "courier-sdk/0.1"
    },
    timeout=5
)

print(
    headers_response.json()["headers"]["X-Client"]
)


# 3. Explore JSON request and response
payload = {
    "awb": "AWB1"
}

post_response = requests.post(
    "https://httpbin.org/post",
    json=payload,
    timeout=5
)

print(post_response.json()["json"])
