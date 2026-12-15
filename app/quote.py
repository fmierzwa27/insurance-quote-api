"""Input validation and fictional annual premium calculation."""

from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict, Field


class QuoteRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    driver_age: int = Field(ge=18, le=100, description="Age in completed years")
    vehicle_value_pln: int = Field(ge=1_000, le=1_000_000, description="Whole PLN")
    claims_last_3_years: int = Field(ge=0, le=20)
    vehicle_mileage_km: int = Field(ge=0, le=1_000_000, description="Total odometer reading in km")


def _mileage_factor(mileage_km: int) -> Decimal:
    if mileage_km <= 50_000:
        return Decimal("0.95")
    if mileage_km <= 100_000:
        return Decimal("1.00")
    if mileage_km <= 200_000:
        return Decimal("1.10")
    if mileage_km <= 300_000:
        return Decimal("1.15")
    return Decimal("1.25")


def calculate_premium(quote: QuoteRequest) -> Decimal:
    """Return the annual premium in PLN, rounded once to the nearest grosz."""
    base = Decimal(quote.vehicle_value_pln) * Decimal("0.02")
    age_factor = Decimal("1.25") if quote.driver_age < 25 else Decimal("1.00")
    claims_factor = 1 + Decimal("0.10") * quote.claims_last_3_years
    mileage_factor = _mileage_factor(quote.vehicle_mileage_km)
    premium = base * age_factor * claims_factor * mileage_factor
    return premium.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
