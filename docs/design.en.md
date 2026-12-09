# Design, mathematical models, and test specification

[日本語](design.md) · English

See the [architecture](../README.en.md#system-architecture), [database schema and ER diagram](../README.en.md#live-database-schema), [CVRP and VRPTW models](../README.en.md#cvrp-and-vrptw-models), and [test commands](../README.en.md#testing) for the v0.1.0 baseline. This document covers v0.2.0.

## Route results and visualization

- Each plan records its input source, solution status, and cost units. Each vehicle records stop order, total demand, capacity, and segment distances and times. Use identifiers because names can repeat.
- The VRPTW Time dimension records service start. Arrival is calculated from the previous stop’s service end plus travel time. The difference between arrival and service start is waiting time, displayed at the next stop. The OR-Tools finalizer fixes times for exported schedules.
- The matrix API supplies distance and duration. Step 2 takes independent matrices and WGS 84 stops, and labels the map as a straight-line schematic. Check cost, terms, and permitted storage before obtaining road geometry.
- Distance is stored in meters, input driving time in seconds, and solver driving time and timestamps in minutes. Utilization is assigned demand divided by capacity. A dash denotes zero capacity.

## PostgreSQL and QGIS

- `delivery_plans` stores the plan ID, creation time, and a versioned JSONB document. The document includes routes and ordered stops and retains derived values needed to regenerate exports. Input matrices are excluded.
- Persist the entire plan in a single transaction and roll back on failure. Saving is explicitly selected separately from ordinary solver execution.
- Export WGS 84 GeoJSON. Stop attributes include vehicle ID and visit order. Segment attributes include vehicle ID, both endpoint orders, and geometry source. QGIS 3.34.4's OGR provider was verified for import, attributes, rendering, project save, and reopening. Other versions are unverified.

## Test specification

| Area | Expected checks |
| --- | --- |
| v0.1.0 regression | PostGIS CVRP, cancellation prompt, mocked matrices, synthetic VRPTW, and infeasible cases |
| Time and capacity | Time windows, waiting and service duration, capacity limits, and utilization boundaries |
| Visualization | Consistent vehicles and stop order across map, schedule, and Gantt chart, with a clear geometry source |
| Persistence | A disposable migrated database preserves counts, order, and totals after save and reload. Verify failures and retries. |
| QGIS | Coordinate system, feature counts, attributes, and overlaid point and route layers |
| External API | Use synthetic data and mocks in ordinary tests. Check request size before approved live calls. |
