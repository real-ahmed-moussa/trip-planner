"""
schemas.py
─────────────────────────────────────────────────────────────────
Pydantic output schemas for the two tasks that return structured data.
Can't live in YAML, so they sit here and are imported by crew.py,
which attaches them to their Task objects via output_pydantic.

  BudgetBreakdown  → attached to budget_task
  ItineraryOutput  → attached to itinerary_task
─────────────────────────────────────────────────────────────────
"""

from pydantic import BaseModel
from typing import List


class BudgetBreakdown(BaseModel):
    total_usd:           float
    flights_usd:         float
    accommodation_usd:   float
    food_usd:            float
    activities_usd:      float
    local_transport_usd: float
    misc_usd:            float
    notes: str   # short cost-of-living note for the destination


class DayPlan(BaseModel):
    day_number:         int
    title:              str
    morning:            str
    afternoon:          str
    evening:            str
    accommodation:      str
    estimated_cost_usd: float


class ItineraryOutput(BaseModel):
    destination:    str
    total_days:     int
    total_cost_usd: float
    days:           List[DayPlan]
    tips:           List[str]   # 5 practical travel tips
