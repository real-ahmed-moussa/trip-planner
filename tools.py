"""
tools.py
─────────────────────────────────────────────────────────────────
Three tools shared across specialist agents:

  search_tool        → SerperDev web search (destination, transport,
                        accommodation, and local-gems agents)
  budget_calculator  → Splits a total budget into category allocations
  currency_converter → Converts between 20 common travel currencies
─────────────────────────────────────────────────────────────────
"""

import json
from crewai_tools import SerperDevTool
from crewai.tools import tool


# Shared by all agents that need to look things up on the web.
search_tool = SerperDevTool()


@tool("budget_calculator")
def budget_calculator(total_budget: float, num_travelers: int, num_days: int) -> str:
    """
    Splits a total USD budget across six travel categories.
    Returns JSON with total, per-person, per-day, and a category breakdown.
    """
    allocations = {
        "Flights":         0.30,
        "Accommodation":   0.28,
        "Food & Dining":   0.18,
        "Activities":      0.12,
        "Local Transport": 0.07,
        "Miscellaneous":   0.05,
    }
    return json.dumps({
        "total_budget_usd": total_budget,
        "per_person_usd":   round(total_budget / max(num_travelers, 1), 2),
        "per_day_usd":      round(total_budget / max(num_days, 1), 2),
        "breakdown": {
            cat: round(total_budget * pct, 2)
            for cat, pct in allocations.items()
        },
    }, indent=2)


@tool("currency_converter")
def currency_converter(amount: float, from_currency: str, to_currency: str) -> str:
    """
    Converts between 20 common currencies using approximate mid-market rates.
    Supported codes: USD EUR GBP JPY CAD AUD CHF MXN THB SGD
                     KRW INR BRL NZD SEK NOK DKK HKD AED TRY
    Returns JSON with the converted amount, rate used, and a verification note.
    """
    # All rates expressed as "1 unit of this currency = X USD"
    TO_USD = {
        "USD": 1.000,  "EUR": 1.090,  "GBP": 1.270,  "JPY": 0.0067,
        "CAD": 0.740,  "AUD": 0.660,  "CHF": 1.120,  "MXN": 0.058,
        "THB": 0.028,  "SGD": 0.750,  "KRW": 0.00075, "INR": 0.012,
        "BRL": 0.200,  "NZD": 0.610,  "SEK": 0.096,  "NOK": 0.096,
        "DKK": 0.146,  "HKD": 0.128,  "AED": 0.272,  "TRY": 0.031,
    }
    src, tgt = from_currency.upper(), to_currency.upper()
    if src not in TO_USD or tgt not in TO_USD:
        return json.dumps({"error": f"Unsupported currency. Supported: {list(TO_USD)}"})

    usd_amount = amount * TO_USD[src]
    converted  = usd_amount / TO_USD[tgt]
    rate       = TO_USD[src] / TO_USD[tgt]

    return json.dumps({
        "original":  {"amount": amount,              "currency": src},
        "converted": {"amount": round(converted, 2), "currency": tgt},
        "rate":      round(rate, 6),
        "note": "Approximate rate — verify with a live source before booking.",
    }, indent=2)
