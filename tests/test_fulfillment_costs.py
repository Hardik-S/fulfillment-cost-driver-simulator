from decimal import Decimal
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fulfillment_costs import (
    calculate_cost,
    load_scenarios,
    reconciliation_summary,
    sensitivity_table,
    variance_bridge,
)


class FulfillmentCostTests(unittest.TestCase):
    def test_baseline_cost_matches_documented_formula(self) -> None:
        scenario = load_scenarios(ROOT / "data" / "synthetic_orders.csv")[0]
        cost = calculate_cost(scenario)
        self.assertEqual(cost.total_cost, Decimal("15732.00"))
        self.assertEqual(cost.unit_cost, Decimal("13.11"))

    def test_variance_bridge_reconciles_first_to_last_total(self) -> None:
        scenarios = load_scenarios(ROOT / "data" / "synthetic_orders.csv")
        first_total = calculate_cost(scenarios[0]).total_cost
        last_total = calculate_cost(scenarios[-1]).total_cost
        bridge = variance_bridge(scenarios[0], scenarios[-1])
        self.assertEqual(sum(bridge.values(), Decimal("0.00")), last_total - first_total)
        self.assertIn("distance", bridge)
        self.assertIn("packaging", bridge)

    def test_sensitivity_table_ranks_unit_cost_drivers(self) -> None:
        scenario = load_scenarios(ROOT / "data" / "synthetic_orders.csv")[0]
        rows = sensitivity_table(scenario)
        top_rows = [row for row in rows if row["unit_cost_delta"] == Decimal("0.78")]
        self.assertEqual({row["driver"] for row in top_rows}, {"avg_distance_km", "carrier_cost_per_km"})
        self.assertEqual({row["direction"] for row in rows}, {"+10%", "-10%"})

    def test_reconciliation_summary_explains_total_delta(self) -> None:
        scenarios = load_scenarios(ROOT / "data" / "synthetic_orders.csv")
        summary = reconciliation_summary(scenarios[0], scenarios[-1])
        self.assertEqual(summary["total_delta"], Decimal("14196.65"))
        self.assertEqual(summary["explained_delta"], Decimal("14196.65"))
        self.assertEqual(summary["rounding_gap"], Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
