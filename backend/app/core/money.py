from decimal import Decimal, ROUND_HALF_UP


def rupees_to_paise(amount: Decimal | float | int | str) -> int:
    """Convert a rupee amount to exact integer paise (1 INR = 100 paise)."""
    dec = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(dec * 100)


def paise_to_rupees(paise: int) -> float:
    """Convert integer paise to a 2-decimal rupee float for JSON responses."""
    return float((Decimal(paise) / Decimal(100)).quantize(Decimal("0.01")))


def format_inr(paise: int) -> str:
    """Format integer paise as an Indian Rupee string."""
    rupees = Decimal(paise) / Decimal(100)
    if rupees == rupees.to_integral_value():
        return f"₹{int(rupees):,}"
    return f"₹{rupees:,.2f}"
