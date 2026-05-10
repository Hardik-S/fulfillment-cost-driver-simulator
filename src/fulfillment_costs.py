from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable


MONEY = Decimal("0.01")


@dataclass(frozen=True)
class Scenario:
    name: str
    orders: int
    avg_distance_km: Decimal
    picks_per_order: Decimal
    carrier_base_cost: Decimal
    carrier_cost_per_km: Decimal
    pick_labor_cost: Decimal
    packaging_cost_per_order: Decimal


@dataclass(frozen=True)
class ScenarioCost:
    scenario: Scenario
    carrier_distance_cost: Decimal
    pick_labor_total: Decimal
    packaging_total: Decimal
    total_cost: Decimal
    unit_cost: Decimal


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def load_scenarios(path: Path) -> list[Scenario]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = csv.DictReader(handle)
        return [
            Scenario(
                name=row["scenario"],
                orders=int(row["orders"]),
                avg_distance_km=Decimal(row["avg_distance_km"]),
                picks_per_order=Decimal(row["picks_per_order"]),
                carrier_base_cost=Decimal(row["carrier_base_cost"]),
                carrier_cost_per_km=Decimal(row["carrier_cost_per_km"]),
                pick_labor_cost=Decimal(row["pick_labor_cost"]),
                packaging_cost_per_order=Decimal(row["packaging_cost_per_order"]),
            )
            for row in rows
        ]


def calculate_cost(scenario: Scenario) -> ScenarioCost:
    distance_cost = scenario.avg_distance_km * scenario.carrier_cost_per_km * scenario.orders
    pick_labor_total = scenario.picks_per_order * scenario.pick_labor_cost * scenario.orders
    packaging_total = scenario.packaging_cost_per_order * scenario.orders
    total = scenario.carrier_base_cost + distance_cost + pick_labor_total + packaging_total
    unit = total / Decimal(scenario.orders)
    return ScenarioCost(
        scenario=scenario,
        carrier_distance_cost=money(distance_cost),
        pick_labor_total=money(pick_labor_total),
        packaging_total=money(packaging_total),
        total_cost=money(total),
        unit_cost=money(unit),
    )


def variance_bridge(start: Scenario, end: Scenario) -> dict[str, Decimal]:
    """Approximate driver bridge by changing one factor at a time."""
    steps = [
        ("volume", {"orders": end.orders}),
        ("distance", {"avg_distance_km": end.avg_distance_km}),
        ("carrier_rate", {"carrier_cost_per_km": end.carrier_cost_per_km, "carrier_base_cost": end.carrier_base_cost}),
        ("pick_complexity", {"picks_per_order": end.picks_per_order, "pick_labor_cost": end.pick_labor_cost}),
        ("packaging", {"packaging_cost_per_order": end.packaging_cost_per_order}),
    ]
    current = start
    current_cost = calculate_cost(current).total_cost
    bridge: dict[str, Decimal] = {}
    for label, updates in steps:
        current = Scenario(
            name=f"{start.name}_to_{end.name}_{label}",
            orders=updates.get("orders", current.orders),
            avg_distance_km=updates.get("avg_distance_km", current.avg_distance_km),
            picks_per_order=updates.get("picks_per_order", current.picks_per_order),
            carrier_base_cost=updates.get("carrier_base_cost", current.carrier_base_cost),
            carrier_cost_per_km=updates.get("carrier_cost_per_km", current.carrier_cost_per_km),
            pick_labor_cost=updates.get("pick_labor_cost", current.pick_labor_cost),
            packaging_cost_per_order=updates.get("packaging_cost_per_order", current.packaging_cost_per_order),
        )
        next_cost = calculate_cost(current).total_cost
        bridge[label] = money(next_cost - current_cost)
        current_cost = next_cost
    return bridge


def format_report(costs: Iterable[ScenarioCost]) -> str:
    lines = ["scenario,total_cost,unit_cost"]
    for cost in costs:
        lines.append(f"{cost.scenario.name},{cost.total_cost},{cost.unit_cost}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python src/fulfillment_costs.py data/synthetic_orders.csv", file=sys.stderr)
        return 2
    scenarios = load_scenarios(Path(argv[1]))
    costs = [calculate_cost(scenario) for scenario in scenarios]
    print(format_report(costs))
    if len(scenarios) >= 2:
        bridge = variance_bridge(scenarios[0], scenarios[-1])
        print("\nvariance_bridge_from_first_to_last")
        for label, value in bridge.items():
            print(f"{label},{value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
