"""Check the example quote through the published HTTP port."""

import json
import time
from http.client import HTTPConnection


def main():
    payload = {"driver_age": 24, "vehicle_value_pln": 50_000, "claims_last_3_years": 1}
    expected = {"annual_premium_pln": "1375.00"}
    deadline = time.monotonic() + 20

    while True:
        connection = HTTPConnection("127.0.0.1", 8080, timeout=3)
        try:
            connection.request(
                "POST", "/quotes", json.dumps(payload), {"Content-Type": "application/json"}
            )
            response = connection.getresponse()
            body = response.read()
        except OSError as error:
            if time.monotonic() >= deadline:
                raise SystemExit(f"API did not become ready: {error}") from error
            time.sleep(0.5)
        else:
            if response.status != 200 or json.loads(body) != expected:
                raise SystemExit(f"Unexpected response: HTTP {response.status} {body!r}")
            print("POST /quotes returned HTTP 200 and 1375.00 PLN")
            return
        finally:
            connection.close()


if __name__ == "__main__":
    main()
