"""
tests.py
─────────────────────────────────────────────────────────────────
Unit tests for tools.py, schemas.py, and the pure helper functions
in app.py. No API keys or network access required — every test
runs fully offline.

Run:
    python tests.py
─────────────────────────────────────────────────────────────────
"""

import json
import sys
import unittest

# ── tools.py ──────────────────────────────────────────────────────────────────

# SerperDevTool hits the network on import; stub it out before importing tools.
import unittest.mock as mock
sys.modules.setdefault(
    "crewai_tools",
    mock.MagicMock(SerperDevTool=mock.MagicMock(return_value=mock.MagicMock())),
)
sys.modules.setdefault("crewai", mock.MagicMock())
sys.modules.setdefault("crewai.tools", mock.MagicMock(tool=lambda name: (lambda f: f)))

from tools import budget_calculator, currency_converter  # noqa: E402


class TestBudgetCalculator(unittest.TestCase):
    def _call(self, total, travelers, days):
        raw = budget_calculator(
            total_budget=total, num_travelers=travelers, num_days=days
        )
        return json.loads(raw)

    def test_basic_totals(self):
        result = self._call(3000, 2, 7)
        self.assertAlmostEqual(result["total_budget_usd"], 3000)
        self.assertAlmostEqual(result["per_person_usd"], 1500)
        self.assertAlmostEqual(result["per_day_usd"], round(3000 / 7, 2), places=1)

    def test_breakdown_sums_to_total(self):
        result = self._call(5000, 1, 10)
        total = sum(result["breakdown"].values())
        self.assertAlmostEqual(total, 5000, places=0)

    def test_all_six_categories_present(self):
        result = self._call(2000, 2, 5)
        expected = {
            "Flights", "Accommodation", "Food & Dining",
            "Activities", "Local Transport", "Miscellaneous",
        }
        self.assertEqual(set(result["breakdown"].keys()), expected)

    def test_single_traveler_guard(self):
        result = self._call(1000, 1, 5)
        self.assertAlmostEqual(result["per_person_usd"], 1000)

    def test_single_day_guard(self):
        result = self._call(1000, 2, 1)
        self.assertAlmostEqual(result["per_day_usd"], 1000)


class TestCurrencyConverter(unittest.TestCase):
    def _call(self, amount, src, tgt):
        raw = currency_converter(
            amount=amount, from_currency=src, to_currency=tgt
        )
        return json.loads(raw)

    def test_usd_to_usd_is_identity(self):
        result = self._call(100, "USD", "USD")
        self.assertAlmostEqual(result["converted"]["amount"], 100, places=2)

    def test_usd_to_eur_direction(self):
        # 1 EUR = 1.090 USD  →  100 USD should buy fewer than 100 EUR
        result = self._call(100, "USD", "EUR")
        converted = result["converted"]["amount"]
        self.assertLess(converted, 100)

    def test_eur_to_usd_direction(self):
        # 1 EUR = 1.090 USD  →  100 EUR should be more than 100 USD
        result = self._call(100, "EUR", "USD")
        converted = result["converted"]["amount"]
        self.assertGreater(converted, 100)

    def test_eur_to_usd_value(self):
        # 100 EUR * 1.090 = 109 USD
        result = self._call(100, "EUR", "USD")
        self.assertAlmostEqual(result["converted"]["amount"], 109.0, places=1)

    def test_round_trip_consistency(self):
        # Converting A→B then B→A should return the original amount
        fwd = json.loads(currency_converter(amount=200, from_currency="GBP", to_currency="JPY"))
        bwd = json.loads(
            currency_converter(
                amount=fwd["converted"]["amount"],
                from_currency="JPY",
                to_currency="GBP",
            )
        )
        self.assertAlmostEqual(bwd["converted"]["amount"], 200, places=0)

    def test_rate_field_matches_conversion(self):
        result = self._call(100, "USD", "JPY")
        expected_converted = 100 * result["rate"]
        self.assertAlmostEqual(result["converted"]["amount"], expected_converted, places=0)

    def test_unsupported_currency_returns_error(self):
        result = self._call(100, "USD", "XYZ")
        self.assertIn("error", result)

    def test_case_insensitive_input(self):
        lower = json.loads(currency_converter(amount=50, from_currency="usd", to_currency="eur"))
        upper = json.loads(currency_converter(amount=50, from_currency="USD", to_currency="EUR"))
        self.assertAlmostEqual(
            lower["converted"]["amount"], upper["converted"]["amount"], places=4
        )


# ── schemas.py ─────────────────────────────────────────────────────────────────

from schemas import BudgetBreakdown, DayPlan, ItineraryOutput  # noqa: E402


class TestBudgetBreakdownSchema(unittest.TestCase):
    def _valid(self):
        return dict(
            total_usd=3000,
            flights_usd=900,
            accommodation_usd=840,
            food_usd=540,
            activities_usd=360,
            local_transport_usd=210,
            misc_usd=150,
            notes="Tokyo is expensive but manageable on this budget.",
        )

    def test_valid_instantiation(self):
        b = BudgetBreakdown(**self._valid())
        self.assertEqual(b.total_usd, 3000)

    def test_missing_field_raises(self):
        data = self._valid()
        del data["notes"]
        with self.assertRaises(Exception):
            BudgetBreakdown(**data)

    def test_model_dump_round_trip(self):
        b = BudgetBreakdown(**self._valid())
        self.assertEqual(BudgetBreakdown(**b.model_dump()), b)


class TestItineraryOutputSchema(unittest.TestCase):
    def _day(self, n=1):
        return dict(
            day_number=n,
            title=f"Day {n}",
            morning="Visit temples",
            afternoon="Street food tour",
            evening="Night market",
            accommodation="Hostel XYZ",
            estimated_cost_usd=120.0,
        )

    def _valid(self):
        return dict(
            destination="Kyoto, Japan",
            total_days=3,
            total_cost_usd=360.0,
            days=[self._day(i) for i in range(1, 4)],
            tips=["Buy a transit pass", "Carry cash"],
        )

    def test_valid_instantiation(self):
        itin = ItineraryOutput(**self._valid())
        self.assertEqual(len(itin.days), 3)

    def test_day_plan_fields(self):
        day = DayPlan(**self._day(2))
        self.assertEqual(day.day_number, 2)
        self.assertEqual(day.estimated_cost_usd, 120.0)

    def test_empty_days_list_allowed(self):
        data = self._valid()
        data["days"] = []
        itin = ItineraryOutput(**data)
        self.assertEqual(itin.days, [])

    def test_model_dump_round_trip(self):
        itin = ItineraryOutput(**self._valid())
        self.assertEqual(ItineraryOutput(**itin.model_dump()), itin)


# ── app.py helper functions ────────────────────────────────────────────────────

# Stub heavy UI imports so we can test pure logic without a display
sys.modules.setdefault("gradio", mock.MagicMock())
sys.modules.setdefault("reportlab", mock.MagicMock())
sys.modules.setdefault("reportlab.lib", mock.MagicMock())
sys.modules.setdefault("reportlab.lib.pagesizes", mock.MagicMock())
sys.modules.setdefault("reportlab.lib.styles", mock.MagicMock())
sys.modules.setdefault("reportlab.lib.units", mock.MagicMock())
sys.modules.setdefault("reportlab.lib.colors", mock.MagicMock())
sys.modules.setdefault("reportlab.platypus", mock.MagicMock())
sys.modules.setdefault("crewai.project", mock.MagicMock(
    CrewBase=lambda cls: cls,
    agent=lambda f: f,
    task=lambda f: f,
    crew=lambda f: f,
))
sys.modules.setdefault("crewai.memory", mock.MagicMock())
sys.modules.setdefault("crewai.memory.storage.ltm_sqlite_storage", mock.MagicMock())

from app import generate_budget_chart, build_itinerary_html  # noqa: E402


class TestGenerateBudgetChart(unittest.TestCase):
    def setUp(self):
        self.breakdown = {
            "Flights": 900,
            "Accommodation": 840,
            "Food & Dining": 540,
            "Activities": 360,
            "Local Transport": 210,
            "Miscellaneous": 150,
        }

    def test_returns_figure(self):
        import matplotlib.pyplot as plt
        fig = generate_budget_chart(self.breakdown)
        self.assertIsInstance(fig, plt.Figure)

    def test_title_contains_total(self):
        fig = generate_budget_chart(self.breakdown)
        ax = fig.axes[0]
        total = sum(self.breakdown.values())
        self.assertIn(f"${total:,.0f}", ax.get_title())

    def test_bar_count_matches_categories(self):
        fig = generate_budget_chart(self.breakdown)
        ax = fig.axes[0]
        self.assertEqual(len(ax.patches), len(self.breakdown))


class TestBuildItineraryHtml(unittest.TestCase):
    def test_none_returns_placeholder(self):
        html = build_itinerary_html(None)
        self.assertIn("No itinerary", html)

    def test_plain_string_falls_back_to_pre(self):
        html = build_itinerary_html("some raw text")
        self.assertIn("<pre", html)
        self.assertIn("some raw text", html)

    def test_dict_renders_days(self):
        data = {
            "destination": "Paris",
            "total_cost_usd": 2000,
            "days": [
                {
                    "day_number": 1,
                    "title": "Arrival",
                    "morning": "Check in",
                    "afternoon": "Eiffel Tower",
                    "evening": "Seine cruise",
                    "accommodation": "Hotel Lumiere",
                    "estimated_cost_usd": 300,
                }
            ],
            "tips": ["Buy a Navigo pass", "Book museums in advance"],
        }
        html = build_itinerary_html(data)
        self.assertIn("Paris", html)
        self.assertIn("Day 1", html)
        self.assertIn("Eiffel Tower", html)
        self.assertIn("Navigo pass", html)

    def test_tips_rendered_as_list(self):
        data = {
            "destination": "Rome",
            "total_cost_usd": 1500,
            "days": [],
            "tips": ["Tip one", "Tip two"],
        }
        html = build_itinerary_html(data)
        self.assertIn("<li>Tip one</li>", html)
        self.assertIn("<li>Tip two</li>", html)

    def test_pydantic_model_accepted(self):
        itin = ItineraryOutput(
            destination="Tokyo",
            total_days=2,
            total_cost_usd=800,
            days=[
                DayPlan(
                    day_number=1,
                    title="Arrival",
                    morning="Rest",
                    afternoon="Shinjuku",
                    evening="Ramen",
                    accommodation="Capsule hotel",
                    estimated_cost_usd=400,
                )
            ],
            tips=["Get a Suica card"],
        )
        html = build_itinerary_html(itin)
        self.assertIn("Tokyo", html)
        self.assertIn("Shinjuku", html)


# ── Runner ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite  = loader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
