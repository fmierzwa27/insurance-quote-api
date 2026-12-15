from decimal import Decimal

import pytest

from app.quote import QuoteRequest, calculate_premium


@pytest.mark.parametrize(
    "age, value, claims, expected",
    [
        pytest.param(22, 60000, 3, "1950.00", id="young-driver-multiple-claims"),
        pytest.param(25, 80000, 20, "4800.00", id="maximum-claims"),
        pytest.param(18, 1000, 0, "25.00", id="minimum-values"),
        pytest.param(100, 1000000, 20, "60000.00", id="maximum-values"),
        pytest.param(24, 80000, 20, "6000.00", id="young-driver-maximum-claims"),
    ],
)
def test_calculate_premium(age, value, claims, expected):
    quote = QuoteRequest(
        driver_age=age,
        vehicle_value_pln=value,
        claims_last_3_years=claims,
        vehicle_mileage_km=75_000,
    )

    result = calculate_premium(quote)

    assert result == Decimal(expected)


@pytest.mark.parametrize(
    "mileage, expected",
    [
        (0, "950.00"),
        (50_000, "950.00"),
        (50_001, "1000.00"),
        (100_000, "1000.00"),
        (100_001, "1100.00"),
        (200_000, "1100.00"),
        (200_001, "1150.00"),
        (300_000, "1150.00"),
        (300_001, "1250.00"),
        (1_000_000, "1250.00"),
    ],
)
def test_mileage_pricing_boundaries(mileage, expected):
    quote = QuoteRequest(
        driver_age=25,
        vehicle_value_pln=50_000,
        claims_last_3_years=0,
        vehicle_mileage_km=mileage,
    )

    assert calculate_premium(quote) == Decimal(expected)
