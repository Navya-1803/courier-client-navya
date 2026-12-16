
## M02 – Authenticated Session Client

Implemented the `FastShipClient` class.

### Features
- Reusable HTTP session using `requests.Session`.
- Bearer-token authentication.
- Default Accept and User-Agent headers.
- Configurable connection and read timeouts.
- Environment variable-based token configuration.
- `FastShipClient.from_env()` factory method.
- Masked authentication headers for safe inspection.
- Session cleanup using `close()` and context manager support.

### Configuration

Set the environment variable:

```powershell
$env:FASTSHIP_TOKEN = "your-token"
```

### Usage

```python
from courier_client import FastShipClient

client = FastShipClient.from_env()

print(client.session.headers["User-Agent"])
print(client.get_safe_headers()["Authorization"])

client.close()
```
