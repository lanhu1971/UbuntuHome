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

## Facility location model (v0.3.0)

Let $j$ index candidate facilities and $i$ index customers. The binary variables $y_j$ and $x_{ij}$ represent opening a site and assigning a customer. Demand is $q_i$, transport cost per unit of demand is $c_{ij}$, fixed opening cost is $f_j$, and site capacity is $Q_j$.

- Both models require $\sum_j x_{ij}=1$ and $x_{ij}\le y_j$. Each customer's demand goes to one open facility.
- P-median requires $\sum_j y_j=p$ and minimizes $\sum_{i,j}q_i c_{ij}x_{ij}$.
- The capacitated model requires $\sum_i q_i x_{ij}\le Q_jy_j$ at each site and minimizes $\sum_{i,j}q_i c_{ij}x_{ij}+\sum_j f_jy_j$.

Use unique string IDs, positive integer demand, and nonnegative integer transport costs for every customer–facility pair. Use the same currency unit for fixed costs and demand-weighted transport costs. The default search limit is 10 seconds. JSON status `OPTIMAL` denotes proven optimality and `FEASIBLE` denotes a solution with unproven optimality. `INFEASIBLE` and `UNKNOWN` contain no assignments.

## Two-echelon facility location model

Binary variables $u_i,v_j$ open factory $i$ and DC $j$. Nonnegative continuous variables $x_{ij}$ ship from factory to DC, and $z_{jk}$ ship from DC to customer $k$. The objective minimizes factory and DC fixed costs plus inbound and outbound transportation costs.

- Total factory shipments are bounded by capacity times the opening flag.
- Shipments to each customer equal its demand.
- Each DC balances inbound and outbound flows, and its outbound flow is bounded by capacity times its opening flag. If no capacity is provided, total demand is a valid upper bound under exact demand satisfaction and zero DC inventory. This replaces the fixed Big-M from the Excel example.

Input JSON includes `factories` (`id`, `capacity`, `fixed_cost`), `distribution_centers` (`id`, optional `capacity`, `fixed_cost`), `customers` (`id`, `demand`), and complete `inbound_unit_cost` and `outbound_unit_cost` matrices. The solver reports open and closed factories and DCs, leg quantities, and cost breakdown. In the Excel reference, C34 is total cost, C35–C38 are the four cost components, D19:D24 and D28:D30 are opening flags, and J19:L24 and J28:L30 are flow variables.
