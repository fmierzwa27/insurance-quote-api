"""Smoke-test POST /quotes through a local or deployed API."""

import argparse
import json
import ssl
import time
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from urllib.parse import urlsplit


def parse_origin(value):
    url = urlsplit(value)
    if (
        url.scheme not in ("http", "https")
        or not url.hostname
        or url.port == 0
        or url.username is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise argparse.ArgumentTypeError("Use the API origin, e.g. https://example.com without /docs")
    if url.scheme == "http" and url.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise argparse.ArgumentTypeError("Use HTTPS for remote deployments")
    return url


def post_quote(url, age, *, wait_for_startup=False):
    payload = {
        "driver_age": age,
        "vehicle_value_pln": 50_000,
        "claims_last_3_years": 1,
        "vehicle_mileage_km": 75_000,
    }
    connection_type = HTTPSConnection if url.scheme == "https" else HTTPConnection
    deadline = time.monotonic() + (60 if url.scheme == "https" else 20)

    while True:
        connection = connection_type(url.hostname, url.port, timeout=10)
        try:
            connection.request(
                "POST", "/quotes", json.dumps(payload), {"Content-Type": "application/json"}
            )
            response = connection.getresponse()
            body = response.read()
            if response.status in (200, 422):
                try:
                    return response.status, json.loads(body)
                except ValueError as error:
                    raise SystemExit(f"Age {age}: invalid JSON (HTTP {response.status})") from error
            if response.status not in (502, 503, 504):
                raise SystemExit(f"Age {age}: unexpected HTTP {response.status}")
            problem = f"HTTP {response.status}"
        except ssl.SSLError as error:
            raise SystemExit(f"Age {age}: {error}") from error
        except (OSError, HTTPException) as error:
            problem = str(error)
        finally:
            connection.close()

        if not wait_for_startup or time.monotonic() >= deadline:
            raise SystemExit(f"Age {age}: request failed: {problem}")
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url", type=parse_origin, default="http://127.0.0.1:8080",
        help="API origin without /docs (default: %(default)s)",
    )
    url = parser.parse_args().base_url
    print(f"Checking POST {url.scheme}://{url.netloc}/quotes")

    for age, premium in [(24, "1375.00"), (25, "1100.00")]:
        status, body = post_quote(url, age, wait_for_startup=(age == 24))
        if status != 200 or body != {"annual_premium_pln": premium}:
            raise SystemExit(
                f"Age {age}: expected HTTP 200 and {premium} PLN, got HTTP {status} {body!r}"
            )
        print(f"PASS age {age}: HTTP 200, {premium} PLN")

    status, body = post_quote(url, 17)
    match status, body:
        case 422, {"detail": [{"loc": ["body", "driver_age"], "type": "greater_than_equal"}]}:
            print("PASS age 17: HTTP 422, driver_age below minimum")
        case _:
            raise SystemExit(f"Age 17: expected a driver_age error, got HTTP {status} {body!r}")


if __name__ == "__main__":
    main()
