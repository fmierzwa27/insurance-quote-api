"""Measure POST /quotes against a local instance of the API."""

from locust import HttpUser, constant, task


class QuoteUser(HttpUser):
    host = "http://127.0.0.1:8001"
    wait_time = constant(0.1)

    @task
    def request_quote(self):
        payload = {
            "driver_age": 24,
            "vehicle_value_pln": 50_000,
            "claims_last_3_years": 1,
            "vehicle_mileage_km": 75_000,
        }

        with self.client.post(
            "/quotes", json=payload, catch_response=True, timeout=5, allow_redirects=False
        ) as response:
            if response.status_code != 200:
                response.failure(f"Expected HTTP 200, got {response.status_code}")
                return

            try:
                quote = response.json()
            except ValueError:
                response.failure("Invalid JSON response")
                return

            if quote != {"annual_premium_pln": "1375.00"}:
                response.failure("Unexpected quote for the reference request")
