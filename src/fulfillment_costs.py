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


def reconciliation_summary(start: Scenario, end: Scenario) -> dict[str, Decimal]:
    """Tie the driver bridge back to the observed first-to-last cost movement."""
    bridge = variance_bridge(start, end)
    total_delta = calculate_cost(end).total_cost - calculate_cost(start).total_cost
    explained_delta = sum(bridge.values(), Decimal("0.00"))
    return {
        "total_delta": money(total_delta),
        "explained_delta": money(explained_delta),
        "rounding_gap": money(total_delta - explained_delta),
    }


def cost_mix(cost: ScenarioCost) -> dict[str, Decimal]:
    """Return each modeled component as a percentage of total cost.

    Recruiters can inspect this output before reading the sensitivity table: it
    shows whether a driver is material in the synthetic baseline instead of
    only showing how the model reacts when a variable changes.
    """
    total = cost.total_cost
    components = {
        "carrier_base": cost.scenario.carrier_base_cost,
        "carrier_distance": cost.carrier_distance_cost,
        "pick_labor": cost.pick_labor_total,
        "packaging": cost.packaging_total,
    }
    rounded = {
        label: ((value / total) * Decimal("100")).quantize(MONEY, rounding=ROUND_HALF_UP)
        for label, value in components.items()
    }
    rounding_gap = Decimal("100.00") - sum(rounded.values(), Decimal("0.00"))
    if rounding_gap:
        largest_component = max(components, key=lambda label: (components[label], label))
        rounded[largest_component] = money(rounded[largest_component] + rounding_gap)
    return rounded


def unit_cost_components(cost: ScenarioCost) -> dict[str, Decimal]:
    """Break modeled cost components into per-order unit economics.

    This complements the percentage mix: a reviewer can see the dollars per
    order attached to each synthetic driver without reconstructing the model in
    a spreadsheet.
    """
    orders = Decimal(cost.scenario.orders)
    return {
        "carrier_base_per_order": money(cost.scenario.carrier_base_cost / orders),
        "carrier_distance_per_order": money(cost.carrier_distance_cost / orders),
        "pick_labor_per_order": money(cost.pick_labor_total / orders),
        "packaging_per_order": money(cost.packaging_total / orders),
    }


def _scenario_with(scenario: Scenario, **updates: Decimal | int) -> Scenario:
    return Scenario(
        name=f"{scenario.name}_sensitivity",
        orders=int(updates.get("orders", scenario.orders)),
        avg_distance_km=updates.get("avg_distance_km", scenario.avg_distance_km),
        picks_per_order=updates.get("picks_per_order", scenario.picks_per_order),
        carrier_base_cost=updates.get("carrier_base_cost", scenario.carrier_base_cost),
        carrier_cost_per_km=updates.get("carrier_cost_per_km", scenario.carrier_cost_per_km),
        pick_labor_cost=updates.get("pick_labor_cost", scenario.pick_labor_cost),
        packaging_cost_per_order=updates.get("packaging_cost_per_order", scenario.packaging_cost_per_order),
    )


def sensitivity_table(scenario: Scenario, pct: Decimal = Decimal("0.10")) -> list[dict[str, Decimal | str]]:
    """Rank one-factor unit-cost sensitivity using the synthetic baseline.

    The table is intentionally local and deterministic: it changes one modeled
    driver at a time while holding the others fixed, which makes the output easy
    for a recruiter or interviewer to reproduce without private business data.
    """
    baseline = calculate_cost(scenario).unit_cost
    numeric_drivers = [
        "avg_distance_km",
        "picks_per_order",
        "carrier_base_cost",
        "carrier_cost_per_km",
        "pick_labor_cost",
        "packaging_cost_per_order",
    ]
    rows: list[dict[str, Decimal | str]] = []
    for driver in numeric_drivers:
        current_value = getattr(scenario, driver)
        for direction, multiplier in (("+10%", Decimal("1.00") + pct), ("-10%", Decimal("1.00") - pct)):
            changed = _scenario_with(scenario, **{driver: current_value * multiplier})
            changed_unit = calculate_cost(changed).unit_cost
            rows.append(
                {
                    "driver": driver,
                    "direction": direction,
                    "unit_cost_delta": money(abs(changed_unit - baseline)),
                }
            )
    return sorted(rows, key=lambda row: (-row["unit_cost_delta"], row["driver"], row["direction"]))


def format_report(costs: Iterable[ScenarioCost]) -> str:
    lines = ["scenario,total_cost,unit_cost"]
    for cost in costs:
        lines.append(f"{cost.scenario.name},{cost.total_cost},{cost.unit_cost}")
    return "\n".join(lines)


def format_sensitivity(rows: Iterable[dict[str, Decimal | str]]) -> str:
    lines = ["driver,direction,unit_cost_delta"]
    for row in rows:
        lines.append(f"{row['driver']},{row['direction']},{row['unit_cost_delta']}")
    return "\n".join(lines)


def format_cost_mix(rows: dict[str, Decimal]) -> str:
    lines = ["component,total_cost_share_pct"]
    for label, value in sorted(rows.items(), key=lambda row: (-row[1], row[0])):
        lines.append(f"{label},{value}")
    return "\n".join(lines)


def format_unit_components(rows: dict[str, Decimal]) -> str:
    lines = ["component,unit_cost"]
    for label, value in sorted(rows.items()):
        lines.append(f"{label},{value}")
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
        print("\nreconciliation_check")
        for label, value in reconciliation_summary(scenarios[0], scenarios[-1]).items():
            print(f"{label},{value}")
    if scenarios:
        print("\ncost_mix_from_first_scenario")
        print(format_cost_mix(cost_mix(costs[0])))
        print("\nunit_cost_components_from_first_scenario")
        print(format_unit_components(unit_cost_components(costs[0])))
        print("\nsensitivity_from_first_scenario")
        print(format_sensitivity(sensitivity_table(scenarios[0])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
