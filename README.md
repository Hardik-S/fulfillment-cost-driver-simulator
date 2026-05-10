# Fulfillment Cost Driver Simulator

Public synthetic-data project for explaining fulfillment cost drivers,
assumption changes, and variance bridges without exposing private employer data.

## Resume Proof Goal

This project backs the operations-finance claim with a reproducible, synthetic
model. It shows how volume, distance, pick labor, packaging, and carrier rates
combine into total fulfillment cost and unit-cost variance.

The data is invented on purpose. No employer records, vendor contracts, customer
orders, or private warehouse metrics are used here.

## File Map

- `data/synthetic_orders.csv`: small scenario dataset with invented lanes.
- `src/fulfillment_costs.py`: typed calculation functions and variance bridge.
- `tests/test_fulfillment_costs.py`: regression checks for core calculations.
- `docs/model-assumptions.md`: assumptions, rejected approaches, and limits.

## Quick Start

```powershell
python -m unittest discover -s tests
python src\fulfillment_costs.py data\synthetic_orders.csv
```

The script prints scenario totals and unit costs. The test suite verifies the
calculation contract used by the command-line report.

## Current Model

Each row represents a synthetic fulfillment lane. The model calculates:

```text
total cost = carrier base + distance cost + pick labor + packaging
unit cost = total cost / order count
```

The variance bridge compares the first and last scenario in the input file. It
decomposes total cost movement into volume, distance, pick labor, packaging, and
rate effects so a reviewer can see which driver mattered most.
