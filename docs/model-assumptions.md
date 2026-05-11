# Model Assumptions

Run date: 2026-05-10

## Decision

Use a small synthetic CSV and pure Python calculations before adding dashboards
or notebooks. This keeps the proof point easy to inspect and avoids pretending
that private employer data exists in the repo.

## Included Drivers

- Order volume.
- Average delivery distance.
- Picks per order.
- Carrier base cost.
- Carrier cost per kilometre.
- Pick labor cost.
- Packaging cost per order.

## Rejected Approaches

- Real company exports: rejected because the repo must be public-safe.
- Random data generation only: rejected because fixed fixtures make reviews and
  tests reproducible.
- Spreadsheet-only model: rejected because Python tests make assumptions easier
  to verify in CI or by a recruiter.

## Limits

This is not a warehouse optimizer. It is a compact variance model that explains
directional cost drivers and gives a reviewer something deterministic to run.

## Reconciliation Check

The CLI prints `reconciliation_check` after the variance bridge. This is a guard
against attractive but incomplete variance storytelling: the reported
`explained_delta` must equal the first-to-last `total_delta`, with any
`rounding_gap` shown explicitly. If a future driver is added, the test suite
should fail until the bridge and reconciliation output are updated together.

## Cost Mix Check

The CLI also prints `cost_mix_from_first_scenario`. This ranks carrier base,
carrier distance, pick labor, and packaging as percentages of the baseline total
cost. The intent is to make model materiality visible before sensitivity output:
a reviewer should be able to see both what changed the most and what mattered
most in the original cost structure.

## Unit Cost Component Check

The CLI now prints `unit_cost_components_from_first_scenario` after the cost mix.
This view keeps the same synthetic baseline but expresses each component as
cost per order. It was added because percentage mix is useful for prioritization,
while per-order dollars are easier to discuss in resume screens, interviews, and
quick model walkthroughs.
