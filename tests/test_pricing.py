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
        claims_last_3_years=claims
    )

    result = calculate_premium(quote)

    assert result == Decimal(expected)