# Changelog

[日本語](CHANGELOG.md) · English

## v0.5.0 (in development)

- Added a directed road matrix CLI with one-way links, prohibited turns, and optional U-turn bans.

- Added `--road-network` to delivery planning to use road-constrained distances and driving times.

- Added network path geometry to HTML and GeoJSON exports when road node coordinates are supplied.

- Added `stop_approaches` to restrict the arrival direction at individual stops.

- Excluded unreachable road arcs so the delivery planner can solve independent, disconnected delivery regions.

## v0.4.0 (in development)

- Added multiple depots, per-vehicle departure and return depots and capacities, and per-depot operating windows to delivery planning.

- Added optional vehicle shifts and customer-specific vehicle eligibility.

- Added an objective for minimizing vehicle fixed and per-minute driving costs, with a cost breakdown in the plan.

- Added paired pickup and delivery on the same vehicle with pickup precedence and load reporting.

- Added a CLI to compare driving-time and vehicle-cost objectives on the same delivery scenario.

## v0.3.0 (in development)

- Added P-median and capacitated facility location solvers with site selection, single-source demand allocation, and a JSON breakdown of transport and fixed costs.
- Added synthetic tests for proven objective values, fixed-cost sensitivity, infeasible demand, and malformed inputs.

- Added an OR-Tools SCIP model for jointly opening factories and distribution centers and optimizing continuous two-echelon flows.

- Added a single-echelon comparison CLI for cost changes, site openings and closures, and customer reassignment.
- Added WGS 84 GeoJSON export for candidate facilities, customers, and single-echelon allocations.
- Added a handoff from single-echelon facility allocations to the existing per-depot VRPTW planner.

## v0.2.0 (2026-12-09)

- Added a delivery plan report with independently supplied matrices, vehicle schedules, a Gantt chart, and a schematic route map.
- Added a PostgreSQL migration to store and reload delivery plans, and GeoJSON export for QGIS.
- Added a synthetic scenario and delivery plan regression tests.
- Verified point and route rendering and project reopening in QGIS 3.34.4.

## Documentation updates

- Added Japanese development and operations documentation and instructions for AI agents.
- Documented the live database schema, differences from the initial SQL, the roadmap, and the v0.2.0 acceptance criteria.

## v0.1.0

- Established the delivery optimization prototype with Python, PostgreSQL/PostGIS, and Google Routes API.
- Implemented PostGIS distance CVRP, comparison of Google road distance and driving time, and VRPTW.
- Tagged commit `25671283b94de874f3bb669711df0f075e516059`.
