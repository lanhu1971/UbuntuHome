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

### Single-echelon formulation

Let $I$ be the customers and $J$ be the candidate facilities. Both models use the following assignment constraints.

$$
\begin{aligned}
\sum_{j\in J} x_{ij} &= 1 && \forall i\in I,\\
x_{ij} &\le y_j && \forall i\in I,\ j\in J,\\
x_{ij},y_j &\in \{0,1\} && \forall i\in I,\ j\in J.
\end{aligned}
$$

P-median fixes the number of open sites at $p$ and minimizes demand-weighted transport cost. This mode omits capacity and fixed opening costs.

$$
\min \sum_{i\in I}\sum_{j\in J} q_i c_{ij}x_{ij}
\qquad \text{s.t.}\qquad \sum_{j\in J}y_j=p.
$$

The capacitated model chooses the number of sites and minimizes transport plus fixed opening costs subject to site capacity.

$$
\min \left(
\sum_{i\in I}\sum_{j\in J} q_i c_{ij}x_{ij}+\sum_{j\in J} f_j y_j
\right)
\qquad \text{s.t.}\qquad
\sum_{i\in I}q_i x_{ij}\le Q_jy_j \quad \forall j\in J.
$$

These expressions correspond to the [CP-SAT implementation](../src/FacLoca/facility_location.py).

Use unique string IDs, positive integer demand, and nonnegative integer transport costs for every customer–facility pair. Use the same currency unit for fixed costs and demand-weighted transport costs. The default search limit is 10 seconds. JSON status `OPTIMAL` denotes proven optimality and `FEASIBLE` denotes a solution with unproven optimality. `INFEASIBLE` and `UNKNOWN` contain no assignments.

## Two-echelon facility location model

Binary variables $u_i,v_j$ open factory $i$ and DC $j$. Nonnegative continuous variables $x_{ij}$ ship from factory to DC, and $z_{jk}$ ship from DC to customer $k$. The objective minimizes factory and DC fixed costs plus inbound and outbound transportation costs.

Let $I$ be the factories, $J$ the DCs, and $K$ the customers.

| Symbol | Meaning |
| --- | --- |
| $F_i,G_j$ | Factory and DC fixed opening costs |
| $a_{ij},b_{jk}$ | Unit shipment costs from factory to DC and from DC to customer |
| $A_i,C_j$ | Factory production and DC throughput capacities |
| $d_k,D$ | Customer demand and total demand |

### Objective function

```math
\min \left( \sum_{i\in I} F_i u_i + \sum_{j\in J} G_j v_j + \sum_{i\in I}\sum_{j\in J} a_{ij}x_{ij} + \sum_{j\in J}\sum_{k\in K} b_{jk}z_{jk} \right)
```

### Constraints

$$
\begin{aligned}
\sum_{j\in J} x_{ij} &\le A_i u_i && \forall i\in I,\\
\sum_{j\in J} z_{jk} &= d_k && \forall k\in K,\\
\sum_{i\in I} x_{ij} &= \sum_{k\in K} z_{jk} && \forall j\in J,\\
\sum_{k\in K} z_{jk} &\le B_j v_j && \forall j\in J,\\
u_i,v_j &\in \{0,1\}, \qquad x_{ij},z_{jk}\ge 0
&& \forall i\in I,\ j\in J,\ k\in K.
\end{aligned}
$$

$$
D=\sum_{k\in K} d_k,\qquad
B_j=\begin{cases}
\min(C_j,D) & \text{if } C_j \text{ is specified},\\
D & \text{otherwise}.
\end{cases}
$$

The constraints enforce factory capacity, exact customer demand, DC flow conservation, and DC throughput linked to DC opening. $B_j$ is the effective DC capacity. Exact demand fulfillment bounds each DC's outbound flow by total demand $D$. Use the smaller of the specified capacity and $D$, or use $D$ when capacity is omitted. Multiple DCs can supply the same customer.

The implementation also bounds each leg by $x_{ij}\le\min(A_i,B_j)$ and $z_{jk}\le\min(B_j,d_k)$, as implied by the model. Binary openings and continuous flows make this a mixed-integer linear program (MILP). [OR-Tools SCIP implementation](../src/FacLoca/scm_solver_examples.py)

Input JSON includes `factories` (`id`, `capacity`, `fixed_cost`), `distribution_centers` (`id`, optional `capacity`, `fixed_cost`), `customers` (`id`, `demand`), and complete `inbound_unit_cost` and `outbound_unit_cost` matrices. The solver reports open and closed factories and DCs, leg quantities, and cost breakdown. In the Excel reference, C34 is total cost, C35–C38 are the four cost components, D19:D24 and D28:D30 are opening flags, and J19:L24 and J28:L30 are flow variables.

### Synthetic solution checks

| Model | Optimal solution check |
| --- | --- |
| P-median | Open the east site only. Transport costs are $4\times5+3\times2=26$. |
| Capacitated single-echelon | Assign 4 units to west and 3 to east. Transport costs are $4\times1+3\times2=10$ and fixed costs are $4+6=10$, for a total of 20. |
| Two-echelon | Open factories `f1` and `f2` and DCs `dc1` and `dc2`. The four cost components are 22, 7, 10, and 12, for a total of 51. |

All three synthetic scenarios returned `OPTIMAL`. The Excel reference's reported network optimum of 2,193,900 remains unverified without the original cost and capacity tables. [Execution and verification guide](facility-location-guide.en.md)

## Multi-depot VRPTW (v0.4.0)

Vehicles have fixed start and end depots and individual capacities. Customer visits respect their service windows, and route endpoints respect the corresponding depot operating windows. Every ID in `depot_ids` identifies a node with zero demand and service time and must be used as a vehicle endpoint. A vehicle with different start and end depots is repositioned even when no customer is assigned, and its driving time is included. Omitting `depot_ids` preserves the original single-depot model with depot ID 1 and a window of 08:00–17:00.

For vehicle shift $[s_k,e_k]$, departure and return times must lie in the intersection of the shift and the corresponding depot window. If customer $i$ specifies a set of eligible vehicles $V_i$, the assigned vehicle must belong to $V_i$. Omitting these settings preserves the existing depot windows and capacity constraints.

With `objective: vehicle_cost`, minimize the sum of each vehicle’s fixed cost, charged when it serves at least one customer, and its per-minute rate times driving time, rounded up on each leg. Empty repositioning incurs only driving cost. Waiting and service do not incur driving cost. If the objective is omitted, minimize driving time as before.

With `pickup_deliveries`, assign both endpoints of each pair to the same vehicle and visit the pickup first, including when service times are equal. Add the quantity at pickup and subtract it at delivery. Ordinary deliveries are loaded at departure, and vehicles finish empty. The onboard load at every stop is between zero and vehicle capacity. Each route’s `load` is its peak load, and each stop’s `load_after` is the onboard quantity after service.

Plan comparison changes only the objective on the same input. Both plans are evaluated with the same fixed fees and driving rates. Deltas are cost-focused minus time-focused. The comparison uses feasible solutions found by the search.

## Directed road network (v0.5.0)

Each edge specifies `from`, `to`, `distance_m`, and `duration_s`. Add a reverse edge when reverse travel is allowed. Each `forbidden_turns` entry specifies the previous node, junction, and next node of a prohibited maneuver. `ban_u_turns` forbids returning immediately to the previous node.

The shortest-path search tracks both current and incoming nodes. It minimizes driving time, then distance for equal times, and reports both from the same path. Each origin–destination pair is evaluated independently, so approach direction is not carried across a delivery stop. The CLI prints the matrix and exits with code 1 if any pair is unreachable.

The delivery plan's `--road-network` reads `road_node_id` in scenario node order and passes the generated distance and time matrices to the solver. The planner excludes unreachable arcs and can solve disconnected delivery regions when each vehicle can visit its customers and reach its designated end depot. With optional road input `coordinates` (road node ID to WGS 84 `[longitude, latitude]`), the plan retains the path used to compute distance and time. HTML and GeoJSON show that path, and GeoJSON labels its `geometry_source` as `road_network`. Inputs without coordinates continue to use straight lines between stops.

`stop_approaches` maps destination nodes to permitted predecessor nodes. The search accepts service arrival only from those approaches and finds the shortest eligible path. Through travel is allowed subject to road and turn constraints. A leg with the same origin and destination node stays at zero.

Add optional `"left_side_stops": {"s": [135.001, 34.0001]}` to the road network JSON to require the delivery point to lie left of travel on arrival at node s. Both delivery points and road node `coordinates` use [longitude, latitude]. For s at [135.001, 34], arrival from due west qualifies and arrival from due east does not. The cross product of the final edge vector and the vector from s to the delivery point must exceed 1e-15 square degrees. Manual approach limits also apply. An empty intersection makes the stop unreachable from other nodes. This local planar approximation assumes a node adjacent to the delivery point. Check parking eligibility and crossing requirements separately.

### Real-world road data and routing engine comparison

| Candidate | Approaches and road constraints | Display, storage, and operations |
| --- | --- | --- |
| Google Routes API | `sideOfRoad` specifies a preferred curb side, and `heading` specifies arrival direction. The two cannot be combined at the same waypoint. | Managed API with contractual display and storage rules. Keep its results out of the persistence workflow intended for independently supplied data. [Location modifiers](https://developers.google.com/maps/documentation/routes/location_modifiers) · [Routes API policies](https://developers.google.com/maps/documentation/routes/policies) |
| OpenStreetMap (OSM) | Road network data source. A separate engine performs routing. Check local data for permitted approaches and stopping locations. | Follow ODbL attribution and conditions for distribution of derivative databases. [OSM copyright and license](https://www.openstreetmap.org/copyright) |
| OSRM | Use `approaches=curb` for curb-side approaches and `bearings` to limit heading. Turn restrictions depend on the extraction profile. | Table returns distance and duration; Route supports GeoJSON. A self-hosted deployment requires extracting and updating OSM data. [OSRM 5.24 API](https://project-osrm.org/docs/v5.24.0/api/) · [OSRM profiles](https://project-osrm.org/docs/v26.4.0/profiles) |
| pgRouting | Uses directed edges and restriction tables in PostgreSQL. Also evaluate an expanded graph that preserves the incoming edge when strict arrival direction is required. | Join the path to PostGIS geometry for QGIS. The 3.8 manual marks the relevant `pgr_trsp` signatures as Proposed and notes a shortest-path limitation. Validate the chosen version and outputs. [pgRouting 3.8 TRSP](https://access.crunchydata.com/documentation/pgrouting/latest/pgr_trsp.html) |

For the next v0.5.0 check, use a small road dataset and compare one-way travel, prohibited turns, unreachable pairs, and required arrival direction against the synthetic test expectations. Verify that the distances and times come from the same paths shown on the map. For OSM data, record extract date, area, routing profile, and attribution. Live API results, real-world parking or entry compliance, and performance have not been verified.
