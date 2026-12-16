"""Investment math, the same formulas as the website's calculator (web/src/lib/finance.ts).

Kept identical on purpose: the Deal Scout agent and the person reading its memo should see the
same numbers the calculator shows. These are estimates, not financial advice.
"""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Assumptions:
    down_payment_pct: float = 20
    interest_rate_pct: float = 6.5
    term_years: int = 30
    property_tax_pct: float = 1.8
    insurance_annual: float = 2400
    maintenance_pct: float = 5
    vacancy_pct: float = 5


def monthly_payment(principal: float, annual_rate_pct: float, years: int) -> float:
    """Standard fixed-rate mortgage payment (principal + interest) per month."""
    n = years * 12
    if principal <= 0 or n <= 0:
        return 0.0
    r = annual_rate_pct / 100 / 12
    if r == 0:
        return principal / n
    return principal * r / (1 - (1 + r) ** -n)


def analyze(price: float, monthly_rent: float, a: Assumptions = Assumptions()) -> dict:
    down_payment = price * a.down_payment_pct / 100
    loan = price - down_payment
    p_and_i = monthly_payment(loan, a.interest_rate_pct, a.term_years)
    tax = price * a.property_tax_pct / 100 / 12
    insurance = a.insurance_annual / 12
    maintenance = monthly_rent * a.maintenance_pct / 100
    vacancy = monthly_rent * a.vacancy_pct / 100
    total_payment = p_and_i + tax + insurance
    cash_flow = monthly_rent - total_payment - maintenance - vacancy
    noi_annual = (monthly_rent - tax - insurance - maintenance - vacancy) * 12
    return {
        "assumptions": asdict(a),
        "monthly_rent": round(monthly_rent),
        "down_payment": round(down_payment),
        "monthly_mortgage": round(p_and_i),
        "monthly_total_payment": round(total_payment),
        "monthly_cash_flow": round(cash_flow),
        "cap_rate_pct": round(noi_annual / price * 100, 2) if price > 0 else 0.0,
        "cash_on_cash_pct": round(cash_flow * 12 / down_payment * 100, 2) if down_payment > 0 else 0.0,
    }
