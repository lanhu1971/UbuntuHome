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

Let <i>j</i> index candidate facilities and <i>i</i> index customers. The binary variables <i>y</i><sub>j</sub> and <i>x</i><sub>ij</sub> represent opening a site and assigning a customer. Demand is <i>q</i><sub>i</sub>, transport cost per unit of demand is <i>c</i><sub>ij</sub>, fixed opening cost is <i>f</i><sub>j</sub>, and site capacity is <i>Q</i><sub>j</sub>.

### Single-echelon formulation

Let <i>I</i> be the customers and <i>J</i> be the candidate facilities. Both models use the following assignment constraints.

```math
\begin{aligned}
\sum_{j\in J} x_{ij} &= 1 && \forall i\in I,\\
x_{ij} &\le y_j && \forall i\in I,\ j\in J,\\
x_{ij},y_j &\in \{0,1\} && \forall i\in I,\ j\in J.
\end{aligned}
```

P-median fixes the number of open sites at <i>p</i> and minimizes demand-weighted transport cost. This mode omits capacity and fixed opening costs.

```math
\min \sum_{i\in I}\sum_{j\in J} q_i c_{ij}x_{ij}
```

```math
\text{s.t.}\quad \sum_{j\in J}y_j=p.
```

The capacitated model chooses the number of sites and minimizes transport plus fixed opening costs subject to site capacity.

```math
\min \left(
\sum_{i\in I}\sum_{j\in J} q_i c_{ij}x_{ij}+\sum_{j\in J} f_j y_j
\right)
```

```math
\text{s.t.}\quad \sum_{i\in I}q_i x_{ij}\le Q_jy_j \quad \forall j\in J.
```

These expressions correspond to the [CP-SAT implementation](../src/FacLoca/facility_location.py).

Use unique string IDs, positive integer demand, and nonnegative integer transport costs for every customer–facility pair. Use the same currency unit for fixed costs and demand-weighted transport costs. The default search limit is 10 seconds. JSON status `OPTIMAL` denotes proven optimality and `FEASIBLE` denotes a solution with unproven optimality. `INFEASIBLE` and `UNKNOWN` contain no assignments.

## Two-echelon facility location model

Binary variables <i>u</i><sub>i</sub>, <i>v</i><sub>j</sub> open factory <i>i</i> and DC <i>j</i>. Nonnegative continuous variables <i>x</i><sub>ij</sub> ship from factory to DC, and <i>z</i><sub>jk</sub> ship from DC to customer <i>k</i>. The objective minimizes factory and DC fixed costs plus inbound and outbound transportation costs.

Let <i>I</i> be the factories, <i>J</i> the DCs, and <i>K</i> the customers.

| Symbol | Meaning |
| --- | --- |
| <i>F</i><sub>i</sub>, <i>G</i><sub>j</sub> | Factory and DC fixed opening costs |
| <i>a</i><sub>ij</sub>, <i>b</i><sub>jk</sub> | Unit shipment costs from factory to DC and from DC to customer |
| <i>A</i><sub>i</sub>, <i>C</i><sub>j</sub> | Factory production and DC throughput capacities |
| <i>d</i><sub>k</sub>, D | Customer demand and total demand |

### Objective function

```math
\begin{aligned}
\min & \Bigl( \sum_{i\in I} F_i u_i + \sum_{j\in J} G_j v_j\\
&{}+ \sum_{i\in I}\sum_{j\in J} a_{ij}x_{ij} + \sum_{j\in J}\sum_{k\in K} b_{jk}z_{jk} \Bigr)
\end{aligned}
```

### Constraints

```math
\begin{aligned}
\sum_{j\in J} x_{ij} &\le A_i u_i && \forall i\in I,\\
\sum_{j\in J} z_{jk} &= d_k && \forall k\in K,\\
\sum_{i\in I} x_{ij} &= \sum_{k\in K} z_{jk} && \forall j\in J,\\
\sum_{k\in K} z_{jk} &\le B_j v_j && \forall j\in J,\\
u_i,v_j &\in \{0,1\} && \forall i\in I,\ j\in J,\\
x_{ij},z_{jk} &\ge 0
&& \forall i\in I,\ j\in J,\ k\in K.
\end{aligned}
```

```math
D=\sum_{k\in K} d_k,\qquad
B_j=\begin{cases}
\min(C_j,D) & \text{if } C_j \text{ is specified},\\
D & \text{otherwise}.
\end{cases}
```

The first four constraints enforce factory capacity, exact demand fulfillment, flow balance at each DC, and an outbound limit that depends on whether the DC is open. Multiple DCs can supply the same customer.

Because the model meets demand exactly, no DC can ship more than total demand `D`. The effective DC capacity `B_j` is the smaller of the specified capacity `C_j` and total demand `D`. If capacity is unspecified, the model uses `D`.

The implementation applies the following bounds implied by these constraints.

| Shipment leg | Shipment bound |
| --- | --- |
| Factory → DC | `x_ij ≤ min(A_i, B_j)` |
| DC → customer | `z_jk ≤ min(B_j, d_k)` |

Binary opening decisions and continuous shipment quantities make this a mixed-integer linear program (MILP). [OR-Tools SCIP implementation](../src/FacLoca/scm_solver_examples.py)

Input JSON includes `factories` (`id`, `capacity`, `fixed_cost`), `distribution_centers` (`id`, optional `capacity`, `fixed_cost`), `customers` (`id`, `demand`), and complete `inbound_unit_cost` and `outbound_unit_cost` matrices. The solver reports open and closed factories and DCs, leg quantities, and cost breakdown. In the Excel reference, C34 is total cost, C35–C38 are the four cost components, D19:D24 and D28:D30 are opening flags, and J19:L24 and J28:L30 are flow variables.

### Synthetic solution checks

| Model | Optimal solution check |
| --- | --- |
| P-median | Open the east site only. Transport costs are 4 × 5 + 3 × 2 = 26. |
| Capacitated single-echelon | Assign 4 units to west and 3 to east. Transport costs are 4 × 1 + 3 × 2 = 10 and fixed costs are 4 + 6 = 10, for a total of 20. |
| Two-echelon | Open factories `f1` and `f2` and DCs `dc1` and `dc2`. The four cost components are 22, 7, 10, and 12, for a total of 51. |

All three synthetic scenarios returned `OPTIMAL`. The Excel reference's reported network optimum of 2,193,900 remains unverified without the original cost and capacity tables. [Execution and verification guide](facility-location-guide.en.md)
