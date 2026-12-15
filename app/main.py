from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.quote import QuoteRequest, calculate_premium

app = FastAPI(
    title="Insurance Quote API",
    version="0.1.0",
    description="Fictional pricing rules for a test automation project.",
)


class QuoteResponse(BaseModel):
    annual_premium_pln: str = Field(pattern=r"^[0-9]+\.[0-9]{2}$", examples=["1375.00"])


@app.post("/quotes")
def create_quote(quote: QuoteRequest) -> QuoteResponse:
    """Calculate an annual premium without storing the request."""
    premium = calculate_premium(quote)
    return QuoteResponse(annual_premium_pln=format(premium, ".2f"))
