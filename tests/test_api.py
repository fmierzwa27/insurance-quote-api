import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture
def valid_payload():
    return {
        "driver_age": 30,
        "vehicle_mileage_km": 75_000,
        "vehicle_value_pln": 50_000,
        "claims_last_3_years": 0,
    }


def assert_validation_error(response, field, error_type):
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert len(errors) == 1
    assert errors[0]["loc"] == ["body", field]
    assert errors[0]["type"] == error_type


def test_post_quote_returns_formatted_annual_premium(valid_payload):
    payload = valid_payload | {"driver_age": 24, "claims_last_3_years": 1}
    response = client.post("/quotes", json=payload)
    assert response.status_code == 200
    assert response.json() == {"annual_premium_pln": "1375.00"}


def test_rounding_after_mileage_factor():
    payload = {
        "driver_age": 24,
        "vehicle_value_pln": 1_002,
        "claims_last_3_years": 1,
        "vehicle_mileage_km": 150_000,
    }

    response = client.post("/quotes", json=payload)

    # 27.555 x 1.10 = 30.3105. Rounding to 27.56 first would give 30.32.
    assert response.status_code == 200
    assert response.json() == {"annual_premium_pln": "30.31"}


@pytest.mark.parametrize(
    "field, value, error_type",
    [
        pytest.param("driver_age", 17, "greater_than_equal",
                     id="underage-driver"),
        pytest.param("vehicle_value_pln", -1000, "greater_than_equal",
                     id="negative-vehicle-value"),
        pytest.param("claims_last_3_years", 21, "less_than_equal",
                     id="too-many-claims"),
        pytest.param("driver_age", 101, "less_than_equal",
                     id="overage-driver"),
        pytest.param("vehicle_value_pln", 999, "greater_than_equal",
                     id="low-vehicle-value"),
        pytest.param("vehicle_value_pln", 1_000_001, "less_than_equal",
                     id="above-maximum-vehicle-value"),
        pytest.param("claims_last_3_years", -1, "greater_than_equal",
                     id="negative-claims"),
        pytest.param("vehicle_mileage_km", -1, "greater_than_equal",
                     id="negative-mileage"),
        pytest.param("vehicle_mileage_km", 1_000_001, "less_than_equal",
                     id="above-maximum-mileage"),
        pytest.param("driver_age", "30", "int_type",
                     id="invalid-driver-age"),
        pytest.param("driver_age", None, "int_type",
                     id="null-driver-age"),
    ],
)
def test_invalid_quote(valid_payload, field, value, error_type):
    valid_payload[field] = value

    response = client.post("/quotes", json=valid_payload)

    assert_validation_error(response, field, error_type)


@pytest.mark.parametrize(
    "field",
    [
        "driver_age",
        "vehicle_value_pln",
        "claims_last_3_years",
        "vehicle_mileage_km",
    ],
)
def test_missing_required_field(valid_payload, field):
    del valid_payload[field]

    response = client.post("/quotes", json=valid_payload)

    assert_validation_error(response, field, "missing")


def test_extra_field(valid_payload):
    valid_payload["discount"] = 10

    response = client.post("/quotes", json=valid_payload)

    assert_validation_error(response, "discount", "extra_forbidden")


def test_valid_quote_without_claims(valid_payload):
    response = client.post("/quotes", json=valid_payload)

    assert response.status_code == 200
    assert response.json() == {"annual_premium_pln": "1000.00"}


def test_premium_preserves_grosze(valid_payload):
    valid_payload["vehicle_value_pln"] = 50_001

    response = client.post("/quotes", json=valid_payload)

    assert response.status_code == 200
    assert response.json() == {"annual_premium_pln": "1000.02"}


def test_maximum_vehicle_value(valid_payload):
    valid_payload["vehicle_value_pln"] = 1_000_000

    response = client.post("/quotes", json=valid_payload)

    assert response.status_code == 200
    assert response.json() == {"annual_premium_pln": "20000.00"}


def test_half_grosz_rounds_up_in_api(valid_payload):
    valid_payload["driver_age"] = 18
    valid_payload["vehicle_value_pln"] = 1_001

    response = client.post("/quotes", json=valid_payload)

    assert response.status_code == 200
    assert response.json() == {"annual_premium_pln": "25.03"}
