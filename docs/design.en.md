# Design, mathematical models, and test specification

[日本語](design.md) · English

See the [architecture](../README.en.md#system-architecture), [database schema and ER diagram](../README.en.md#live-database-schema), [CVRP and VRPTW models](../README.en.md#cvrp-and-vrptw-models), and [test commands](../README.en.md#testing) for the v0.1.0 baseline. This document covers v0.2.0.

## STEP 6 · Local web preview (v1.0.0)

By default the dashboard runs on loopback at `/`. With `--lan`, bind to the specified private IPv4 address and accept connections only from its subnet. Check Host and Origin for recalculation and withhold the map key on LAN. At startup, solve the same VRPTW twice under the existing time and cost objectives. Cost both feasible plans using the same vehicle rates. Fleet KPIs include all routes. Count a vehicle when it visits a customer or travels a positive distance. Vehicle selection filters only the diagram and schedule. Verify both objectives, the selected JSON download, mobile layout and escaped scenario labels. The default diagram requires no database writes or external requests.

The local editor posts stop selections, per-vehicle start and return depot IDs and editable numeric fields to `POST /solve`. Include added vehicles, locations, user-entered addresses and selected road IDs on each request. Address-only edits preserve travel matrices. Google map clicks and searches suggest the closest available network point for user confirmation. Assign IDs in insertion order from the startup scenario. Rebuild distance, duration and geometry matrices when adding or moving locations on the supplied network. Reject unknown or occupied road points. Exclude unused depots from routing but retain them in the editor. Keep the original node order and vehicles. Subset both matrix axes and road geometry, remap forbidden arcs and keep pickup and delivery pairs together. Run both existing VRPTW objectives with the same edited constraints. Publish a new `/?run=…` page only if both succeed. Retain eight pages in memory. Check that excluded stops can be restored, capacity changes affect assignments and invalid or unsolved requests preserve the last result.

The independent facility tab runs the single-stage CP-SAT models below at startup. The demo uses three cost units per grid step per demand unit. With total demand 42, the capacitated optimum opens West, North and East for 507 transport plus 380 fixed. P-Median at p=2 yields 567 transport only. Do not compare these totals as savings. The diagram connects customers to sites directly. Filtering leaves overall KPIs unchanged. No assignments are drawn for infeasible or unknown results.

The two-echelon view runs the SCIP model below at startup. Check that DC1 receives and ships 6, DC2 receives and ships 4, customer a receives 6 + 1 and customer b receives 3. The four costs sum to 51. A DC filter changes only the detail rows. When no solution is available the view omits flows and displays no cost value.

The local editor posts capacities, optional fixed shipments and demands to `/network/solve`. IDs, fixed costs and transport rates stay unchanged. The optional `fixed_shipment` field on a factory or DC fixes total outbound flow. For specified factories and DCs, respectively, add the following equalities to the existing MILP. Omitted fields impose no equality. The objective, flow conservation and capacity constraints still apply.

```math
\sum_{j\in J} x_{ij}=s_i,\qquad
\sum_{k\in K} z_{jk}=t_j
```

Here `s_i` and `t_j` are the specified factory and DC quantities. In the demo, fixing f1 at 4 and dc1 at 3 and changing demand for a to 6 yields a proven optimum of 61. If a new solve fails, keep the previous result and flag the unapplied changes.

Leaflet 1.9.4 runs locally with its [license](../src/web/vendor/leaflet/LICENSE). Selecting OpenStreetMap requests visible tiles from the browser. Test with mock tiles and verify that vehicle and facility filters update overlays, the five demo shipments display quantities, and switching to the diagram preserves solver results. Demo coordinates are for display only.

The Google Maps background in Delivery routes follows plan and vehicle selections. The labeled SCM tab preserves the complete vehicle trip and schedule using the objective and vehicle index in the URL fragment. External Google Maps directions links use up to four consecutive legs, sharing the endpoint at each split. Markers show the visit number and stop name. Links display endpoint and waypoint names while retaining the original coordinates in the URL. Verify that concatenation restores the stop order and that vehicle selection applies to links, KML and overlays. The overlay uses the original leg coordinates without a new route request. Only the local server supplies the dedicated browser key on selection. Standalone HTML omits it. Mock automatic loading, manual entry and authentication failure with diagram fallback.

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

## Multi-depot VRPTW (v0.4.0)

Vehicles have fixed start and end depots and individual capacities. Customer visits respect their service windows, and route endpoints respect the corresponding depot operating windows. Every ID in `depot_ids` identifies a node with zero demand and service time and must be used as a vehicle endpoint. A vehicle with different start and end depots is repositioned even when no customer is assigned, and its driving time is included. Omitting `depot_ids` preserves the original single-depot model with depot ID 1 and a window of 08:00–17:00.

For vehicle shift [<i>s</i><sub>k</sub>, <i>e</i><sub>k</sub>], departure and return times must lie in the intersection of the shift and the corresponding depot window. If customer <i>i</i> specifies a set of eligible vehicles <i>V</i><sub>i</sub>, the assigned vehicle must belong to <i>V</i><sub>i</sub>. Omitting these settings preserves the existing depot windows and capacity constraints.

With `objective: vehicle_cost`, minimize the sum of each vehicle’s fixed cost, charged when it serves at least one customer, and its per-minute rate times driving time, rounded up on each leg. Empty repositioning incurs only driving cost. Waiting and service do not incur driving cost. If the objective is omitted, minimize driving time as before.

With `pickup_deliveries`, assign both endpoints of each pair to the same vehicle and visit the pickup first, including when service times are equal. Add the quantity at pickup and subtract it at delivery. Ordinary deliveries are loaded at departure, and vehicles finish empty. The onboard load at every stop is between zero and vehicle capacity. Each route’s `load` is its peak load, and each stop’s `load_after` is the onboard quantity after service.

Plan comparison changes only the objective on the same input. Both plans are evaluated with the same fixed fees and driving rates. Deltas are cost-focused minus time-focused. The comparison uses feasible solutions found by the search.

## Directed road network (v0.5.0)

Each edge specifies `from`, `to`, `distance_m`, and `duration_s`. Add a reverse edge when reverse travel is allowed. Each `forbidden_turns` entry specifies the previous node, junction, and next node of a prohibited maneuver. `ban_u_turns` forbids returning immediately to the previous node.

The shortest-path search tracks both current and incoming nodes. It minimizes driving time, then distance for equal times, and reports both from the same path. Each origin–destination pair is evaluated independently, so approach direction is not carried across a delivery stop. The CLI prints the matrix and exits with code 1 if any pair is unreachable.

The delivery plan's `--road-network` reads `road_node_id` in scenario node order and passes the generated distance and time matrices to the solver. The planner excludes unreachable arcs and can solve disconnected delivery regions when each vehicle can visit its customers and reach its designated end depot. With optional road input `coordinates` (road node ID to WGS 84 `[longitude, latitude]`), the plan retains the path used to compute distance and time. HTML and GeoJSON show that path, and GeoJSON labels its `geometry_source` as `road_network`. Inputs without coordinates continue to use straight lines between stops.

### OSM road import specification

The [importer](../src/road_network/osm_pilot.py) reads small local [OSM XML](https://wiki.openstreetmap.org/wiki/OSM_XML) extracts. It supports the following subset of [OSM elements](https://wiki.openstreetmap.org/wiki/Elements).

| Input | Conversion to road network JSON |
| --- | --- |
| `node` | Keep string IDs. Store `lon` and `lat` for nodes used by edges in `coordinates[id]` as WGS 84 [longitude, latitude] in degrees. |
| `way` | Create edges between consecutive `nd ref` entries. Skip pairs with identical IDs or missing coordinates without bridging gaps. Crossings connect only at shared nodes. Merge duplicate directed pairs. |
| `highway` | Accept `motorway`, `trunk`, `primary`, `secondary`, `tertiary`, `unclassified`, `residential`, `service`, `living_street`, `motorway_link`, `trunk_link`, `primary_link`, `secondary_link`, `tertiary_link`. |
| Access | Take the first present value in `motorcar → motor_vehicle → vehicle → access`, defaulting to `yes`. Accept only `yes`, `designated`, and `permissive`. |
| [`oneway`](https://wiki.openstreetmap.org/wiki/Key:oneway) | Use listed order for `yes/1/true`, reverse for `-1`, and both for `no/0/false`. When omitted, use listed order for `junction=roundabout` or `highway=motorway`, otherwise both. Skip unknown values and count them in `unsupported_oneway_ways`. |
| Edge weights | Compute haversine distance d in metres on a sphere of radius 6,371,000 m. Apply Python rounding per edge with `distance_m = max(1, round(d))` and `duration_s = max(1, round(distance_m * 0.12))`. This assumes 30 km/h throughout and ignores signals and actual speeds. |

`python -m src.road_network.osm_pilot area.osm A S > network.json` sets `stop_nodes` in argument order using road node IDs and writes credit in `attribution`. Include all roads and nodes referenced by restrictions in the extract. The `import_stats` counters `imported_restrictions` and `skipped_restrictions` count relations. Review `skipped_restriction_reasons` because skipped restrictions do not affect routing.

### Arrival direction for left-side parking

The [matrix calculation](../src/road_network/matrix.py) checks **whether the delivery point is left of the vehicle on arrival**. It ignores [OSM street parking data](https://wiki.openstreetmap.org/wiki/Street_parking) such as `parking:left`. Check stopping and parking eligibility, available space and crossing requirements separately.

Assign roadside delivery point P to `left_side_stops[S]` manually. S is the corresponding road node and A the predecessor. Read A and S from `coordinates`. For all points x is longitude and y latitude. Missing candidate coordinates cause an input error.

![Travel from A to S with P on the left](left-side-arrival.svg)

**A** approach · **S** road stop · **P** delivery point

When travelling from A to S, P lies to the left in this example. The cross product C of A→S and S→P determines the side in square degrees.

```math
C=(x_S-x_A)(y_P-y_S)-(y_S-y_A)(x_P-x_S)
```

| Condition | Position | Left-side arrival |
| --- | --- | --- |
| `C > 10⁻¹⁵` | Left | Allowed |
| `C < 0` | Right | Prohibited |
| `0 ≤ C ≤ 10⁻¹⁵` | On the line or within tolerance | Prohibited |

1. Enumerate incoming edges A→S, limiting A to `stop_approaches[S]` when supplied.
2. Keep only approaches that pass the table’s left-side test. This local planar approximation ignores road offset and lane width.
3. Allow through travel from other directions and continue searching for an eligible arrival. If none exists, both metrics are `null` and `unreachable_pairs` lists the zero-based origin and destination indices. Restrictions apply per road node across customers. Same-node legs remain zero without an approach check.

### U-turn bans and turn restrictions

- **Immediate reversal** — With `ban_u_turns=true`, reject A→B→A.
- **Junction-specific ban** — At a junction covered by an OSM `no_u_turn` restriction, reject the specified incoming-to-outgoing edge transition.
- **Multi-way ban** — Reject paths that traverse a complete node sequence listed in `forbidden_sequences`.

The importer reads [OSM turn restrictions](https://wiki.openstreetmap.org/wiki/Relation:restriction) from `type=restriction` relations with one `from` way, a `via` node or ordered ways, and one `to` way. It requires a unique directed match. It skips relations with `except` or `restriction:*`, unsupported members, no match or multiple matches.

| Condition | Decision for A→B→D |
| --- | --- |
| `ban_u_turns=true` | Reject D=A throughout the network. The default is `false`. This node equality test uses no angles and alone cannot detect reversals reaching another node. |
| Node B as `via` | Combine incoming A→B and outgoing B→D. For `no_u_turn` on the same way retain only D=A candidates. Distinct ways can match even when D≠A. Store prohibited triples in `forbidden_turns`. |
| Ways as `via` | Traverse each way end to end in a permitted direction in relation order. Skip via ways with repeated nodes. For `no_*`, store the full entry-to-exit sequence of at least four nodes in `forbidden_sequences`. Only a complete match blocks travel. |
| `only_*` | At every branch after entry, combine all permitted next nodes for the same history and prohibit the rest. Store triples in `forbidden_turns` and longer sequences in `forbidden_sequences`. |

The search retains the incoming edge and the longest history suffix matching a prohibited sequence prefix. It rejects a new transition if the immediate reversal rule, a prohibited triple or a prohibited sequence matches. Explicit restrictions remain active with `ban_u_turns=false`. **History resets at every delivery leg, so a reversal across a service stop escapes detection.**

### Worked example and acceptance criteria

```json
{
  "edges": [
    {"from": "E", "to": "S", "distance_m": 90, "duration_s": 11},
    {"from": "S", "to": "W", "distance_m": 90, "duration_s": 11},
    {"from": "W", "to": "S", "distance_m": 90, "duration_s": 11}
  ],
  "coordinates": {"W": [135, 34], "S": [135.001, 34], "E": [135.002, 34]},
  "stop_nodes": ["E", "S"],
  "left_side_stops": {"S": [135.001, 34.0001]},
  "ban_u_turns": false
}
```

The delivery point lies north of S. W→S gives C ≈ +10⁻⁷ and E→S gives C ≈ −10⁻⁷. Each row independently modifies the example for travel from E to S.

| Change | Selected path | Distance and duration |
| --- | --- | --- |
| Remove `left_side_stops` | E→S | 90 m, 11 s |
| None | E→S→W→S (first visit passes through S) | 270 m, 33 s |
| Set `ban_u_turns=true` | Unreachable because S→W→S is blocked | `null`, `null` |
| Add `forbidden_turns=[["S","W","S"]]` | Unreachable under the explicit ban | `null`, `null` |

### Compare road constraints on a round trip

```bash
python -m src.delivery.compare_plans tests/fixtures/road_side_scenario.json --road-network tests/fixtures/road_side_comparison.json
```

Keep the scenario objective, explicit turn bans and manual approaches fixed. Override the network’s immediate reversal flag and toggle its required `left_side_stops` mapping. Supply each vehicle’s `fixed_cost` and `cost_per_driving_minute`. The synthetic example uses 100 per active vehicle plus 10 per driving minute.

| Case | Distance (m) | Driving (min) | Cost |
| --- | ---: | ---: | ---: |
| `baseline` | 6000 | 12 | 220 |
| `left_only` | 8000 | 16 | 260 |
| `ban_only` | 6000 | 12 | 220 |
| `both` | 9000 | 18 | 280 |

The immediate reversal rule applies within each leg. Travel history resets at service stops. These are feasible results. If the solver returns no plan, the case reports `no_solution_found`. The difference from baseline is null if either plan is missing.

### Real-world road data and routing engine comparison

| Candidate | Approaches and road constraints | Display, storage, and operations |
| --- | --- | --- |
| Google Routes API | `sideOfRoad` specifies a preferred curb side, and `heading` specifies arrival direction. The two cannot be combined at the same waypoint. | Managed API with contractual display and storage rules. Keep its results out of the persistence workflow intended for independently supplied data. [Location modifiers](https://developers.google.com/maps/documentation/routes/location_modifiers) · [Routes API policies](https://developers.google.com/maps/documentation/routes/policies) |
| OpenStreetMap (OSM) | Road network data source. A separate engine performs routing. Check local data for permitted approaches and stopping locations. | Follow ODbL attribution and conditions for distribution of derivative databases. [OSM copyright and license](https://www.openstreetmap.org/copyright) |
| OSRM | Use `approaches=curb` for curb-side approaches and `bearings` to limit heading. Turn restrictions depend on the extraction profile. | Table returns distance and duration; Route supports GeoJSON. A self-hosted deployment requires extracting and updating OSM data. [OSRM 5.24 API](https://project-osrm.org/docs/v5.24.0/api/) · [OSRM profiles](https://project-osrm.org/docs/v26.4.0/profiles) |
| pgRouting | Uses directed edges and restriction tables in PostgreSQL. Also evaluate an expanded graph that preserves the incoming edge when strict arrival direction is required. | Join the path to PostGIS geometry for QGIS. The 3.8 manual marks the relevant `pgr_trsp` signatures as Proposed and notes a shortest-path limitation. Validate the chosen version and outputs. [pgRouting 3.8 TRSP](https://access.crunchydata.com/documentation/pgrouting/latest/pgr_trsp.html) |

For the next v0.5.0 check, use a small road dataset and compare one-way travel, prohibited turns, unreachable pairs, and required arrival direction against the synthetic test expectations. Verify that the distances and times come from the same paths shown on the map. For OSM data, record extract date, area, routing profile, and attribution. Live API results, real-world parking or entry compliance, and performance have not been verified.
