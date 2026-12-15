from decimal import Decimal
from unittest import TestCase

from pydantic import ValidationError

from app.quote import QuoteRequest, calculate_premium


VALID = {
    "driver_age": 25,
    "vehicle_value_pln": 50_000,
    "claims_last_3_years": 0,
    "vehicle_mileage_km": 75_000,
}


class PricingTests(TestCase):
    def test_age_25_pays_base_rate(self):
        self.assertEqual(calculate_premium(QuoteRequest(**VALID)), Decimal("1000.00"))

    def test_age_24_pays_young_driver_surcharge(self):
        quote = QuoteRequest.model_validate(VALID | {"driver_age": 24})
        self.assertEqual(calculate_premium(quote), Decimal("1250.00"))

    def test_two_claims_add_twenty_percent(self):
        quote = QuoteRequest.model_validate(VALID | {"claims_last_3_years": 2})
        self.assertEqual(calculate_premium(quote), Decimal("1200.00"))

    def test_age_and_claims_factors_multiply(self):
        quote = QuoteRequest.model_validate(VALID | {"driver_age": 24, "claims_last_3_years": 1})
        self.assertEqual(calculate_premium(quote), Decimal("1375.00"))

    def test_half_grosz_rounds_up(self):
        quote = QuoteRequest.model_validate(VALID | {"driver_age": 18, "vehicle_value_pln": 1_001})
        self.assertEqual(calculate_premium(quote), Decimal("25.03"))

    def test_rounding_happens_after_both_factors(self):
        quote = QuoteRequest.model_validate(
            VALID | {"driver_age": 24, "vehicle_value_pln": 1_003, "claims_last_3_years": 1}
        )
        # 25.075 x 1.10 = 27.5825. Rounding early would give 27.59.
        self.assertEqual(calculate_premium(quote), Decimal("27.58"))


class ValidationTests(TestCase):
    def test_inclusive_limits(self):
        for age, value, claims, mileage in [(18, 1_000, 0, 0), (100, 1_000_000, 20, 1_000_000)]:
            with self.subTest(age=age, value=value, claims=claims, mileage=mileage):
                QuoteRequest(
                    driver_age=age,
                    vehicle_value_pln=value,
                    claims_last_3_years=claims,
                    vehicle_mileage_km=mileage,
                )

    def test_invalid_inputs(self):
        bad_inputs = [
            {"driver_age": 17},
            {"driver_age": 101},
            {"driver_age": "25"},
            {"vehicle_value_pln": 999},
            {"vehicle_value_pln": 1_000_001},
            {"vehicle_value_pln": 1_000.50},
            {"claims_last_3_years": -1},
            {"claims_last_3_years": 21},
            {"claims_last_3_years": False},
            {"vehicle_mileage_km": "75000"},
            {"vehicle_mileage_km": 75_000.0},
            {"vehicle_mileage_km": False},
            {"vehicle_mileage_km": None},
            {"unknown_field": 1},
        ]
        for change in bad_inputs:
            with self.subTest(change=change), self.assertRaises(ValidationError):
                QuoteRequest.model_validate(VALID | change)

    def test_all_fields_are_required(self):
        for field in VALID:
            data = VALID.copy()
            del data[field]
            with self.subTest(field=field), self.assertRaises(ValidationError):
                QuoteRequest(**data)
