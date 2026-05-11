from decimal import Decimal
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fulfillment_costs import (
    calculate_cost,
    cost_mix,
    format_cost_mix,
    format_unit_components,
    load_scenarios,
    reconciliation_summary,
    sensitivity_table,
    unit_cost_components,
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

    def test_cost_mix_identifies_material_components(self) -> None:
        scenario = load_scenarios(ROOT / "data" / "synthetic_orders.csv")[0]
        mix = cost_mix(calculate_cost(scenario))
        self.assertEqual(mix["carrier_distance"], Decimal("59.26"))
        self.assertEqual(mix["pick_labor"], Decimal("20.75"))
        self.assertEqual(sum(mix.values(), Decimal("0.00")), Decimal("100.00"))

    def test_cost_mix_report_sorts_largest_component_first(self) -> None:
        scenario = load_scenarios(ROOT / "data" / "synthetic_orders.csv")[0]
        report = format_cost_mix(cost_mix(calculate_cost(scenario))).splitlines()
        self.assertEqual(report[0], "component,total_cost_share_pct")
        self.assertEqual(report[1], "carrier_distance,59.26")

    def test_unit_cost_components_reconcile_to_unit_cost(self) -> None:
        scenario = load_scenarios(ROOT / "data" / "synthetic_orders.csv")[0]
        cost = calculate_cost(scenario)
        components = unit_cost_components(cost)
        self.assertEqual(components["carrier_distance_per_order"], Decimal("7.77"))
        self.assertEqual(sum(components.values(), Decimal("0.00")), cost.unit_cost)

    def test_unit_component_report_has_stable_component_order(self) -> None:
        scenario = load_scenarios(ROOT / "data" / "synthetic_orders.csv")[0]
        report = format_unit_components(unit_cost_components(calculate_cost(scenario))).splitlines()
        self.assertEqual(report[0], "component,unit_cost")
        self.assertEqual(report[1], "carrier_base_per_order,2.00")


if __name__ == "__main__":
    unittest.main()
