# Development log

[日本語](development-log.md) · English

## 2026-12-06 — Step 1 verification

- Inspected PostgreSQL 16.15 and PostGIS 3.4.2 in read-only mode. The initial SQL lacked the live VRPTW time-window columns and check constraint.
- Checked dependencies, Python syntax, live database connectivity, PostGIS CVRP, approval-prompt cancellation, mocked matrices, and synthetic VRPTW. Added seven documentation files.
- GitHub and local `main` both pointed to `25671283b94de874f3bb669711df0f075e516059` at the time of inspection.

## 2026-12-06 — Step 2 implementation and testing

- Started Step 2 with user approval. Visualization and storage use independent matrices with storage rights. No live Routes API calls were made.
- Added visit-time extraction to VRPTW for reporting, including a stop map, arrival/waiting/service schedules, a Gantt chart, totals, and point and segment layers for QGIS.
- Changed plan identifiers to UUID v5 because Python 3.12 did not support the v8 generation argument.
- Verified saving, reloading, duplicate prevention, and rollback in disposable PostgreSQL. Sorted object keys on export so JSONB key reordering no longer changes the output bytes.
- Kept the existing database untouched and retained approval before commits, pushes, and release tags.

### Verification results

- All five synthetic and disposable PostgreSQL tests passed. The exported HTML, plan JSON, and two GeoJSON files were byte-identical after reload.
- Headless Chrome verified vehicle selection, the schedule, and waiting intervals in the Gantt chart.
- GDAL verified six stops, three route segments, EPSG:4326, and vehicle and stop order attributes. Native QGIS verification followed on 2026-12-07.
- Rechecked legacy database connectivity, PostGIS CVRP, and cancellation prompts for the Google matrix, comparison, and VRPTW tools.

## 2026-12-07 — Step 2 QGIS verification

- Unpacked QGIS 3.34.4 (Prizren) in a temporary directory. The QGIS OGR provider read six stops and three segments. Verified EPSG:4326, geometry types, vehicle IDs, stop order, and segment order.
- Rendered both layers in one PNG and saved and reopened the QGIS project. Verified relative GeoJSON references. Sample outputs are in `data/qgis-sample/`.
- Saved the Google Maps screenshot and reopen link separately in `data/google-maps-sample/`. QGIS verification used the synthetic scenario.

### Google road geometry preparation

- Added a `computeRoutes` request for GeoJSON LineString geometry that preserves vehicle stop order from the plan JSON. The command validates input by default and sends one request only with `--request`.
- Validates the response geometry in memory. A Google basemap and attribution are required for display in QGIS. Live API behavior and road geometry display remain unverified.

## 2026-12-09 — v0.2.0 release

- With user approval, published annotated tag `v0.2.0` on verified commit `b32b0bc15aaaaa0797d15aa591a1832f3f80214c` and confirmed the existing `v0.1.0` tag.
- The release includes straight-line route display in QGIS. The Google basemap and live road route display remain unverified.

### Start of v0.3.0 facility location optimization

- Implemented P-median and capacitated facility location on synthetic inputs using OR-Tools CP-SAT. No live database or external API access was used.
- P-median selected only the east facility with a transport cost of 26. The capacitated model opened both facilities with a transport cost of 10 and fixed costs of 10. Both objectives were proven optimal under their respective models, which use different opening rules and cost terms.
- Added the Excel reference's two-echelon factory-to-DC-to-customer model with OR-Tools SCIP. The synthetic optimum was 51. Tests verified zero flow through closed sites, split demand across DCs, and infeasibility with insufficient capacity.
- Reproduced the reference shipment LP with OR-Tools GLOP: 30 units for Store A, 20 for Store B, and profit of 7,200. The reported Excel network cost of 2,193,900 remains unverified without the original tables.

### Source package organization

- Moved implementations into shared `integrations`, Step 1 `Vrp`, Step 2 `delivery`, and Step 3 `FacLoca` packages. Removed the duplicate compatibility entrypoints. Run the package modules directly.
- The Google connectivity check now runs only when explicitly launched. Importing its module sends no API request.

### Facility consolidation scenario comparison

- Added JSON comparison for two single-echelon scenarios with the same customer demand. The output includes cost differences, site openings and closures, and reassignments. In the synthetic case, consolidation at the east site increased total cost from 20 to 32 and moved four units of customer A’s demand from west to east.
- Omit comparative deltas if one scenario yields no solution, and flag comparisons with unproven optimality.

### Allocation export for QGIS

- Exported single-echelon facilities, customers, and straight allocation links as WGS 84 GeoJSON. Verified all three layers, coordinate systems, feature counts, attributes, and project reopening for both scenarios in QGIS 3.34.4.

### Delivery planning handoff

- Exported one VRPTW input per active facility, carrying customer windows, vehicles, and an independent directed cost matrix. Verified the existing solver and HTML report for the two-site baseline and the one-site consolidation.
- Both plans visited each of the two customers once within vehicle capacity and service windows. No live database or Google API was used.

### v0.4.0 multi-depot routing

- Added explicit multi-depot inputs. Verified two depots, different vehicle capacities and depot windows, different start/end depots, and repositioning a vehicle without customer assignments on synthetic data.

- Added vehicle shifts intersected with depot windows and customer-specific vehicle eligibility. Verified rejection of unknown vehicle IDs and shifts that do not overlap the depot window.

- Added the optional vehicle cost objective. On the synthetic case, the lower-cost east vehicle was selected, the unused vehicle incurred no cost, and total cost was 139.

- Added same-vehicle, precedence, and onboard capacity constraints for pickups and deliveries. The synthetic example picks up four units and returns to zero after delivery.

- Verified a synthetic comparison: 2.2 km, 5 min, and cost 150 for the time-focused plan versus 6.1 km, 11 min, and cost 21 for the cost-focused plan.

### Start of v0.5.0 road network work

- Verified directed edges, turn-restricted detours, U-turn bans, and unreachable paths on a synthetic graph. The outbound and return paths were 600 m and 60 seconds, and 400 m and 40 seconds, respectively. No external map data was used.

- Connected the road matrix to the delivery CLI. The synthetic network with a prohibited turn produced a 1,000 m round trip and two driving minutes in the plan.

- Exported shortest-path geometry to HTML and GeoJSON when road node coordinates are supplied. Verified that the synthetic outbound path includes the junction and detour nodes used to avoid the prohibited turn.

- Added permitted destination approaches. Verified that the synthetic scenario rejects the 250 m path from the wrong direction and uses a 600 m path with the permitted arrival in both the matrix and geometry.

- Removed unreachable road arcs from the OR-Tools search. Verified that separate east/west depots serve local customers and that a single-depot case without a return path has no feasible solution.

- Compared Google Routes API, OSM, OSRM, and pgRouting using published documentation for approach direction, mapping, and storage. No live services were called.

- Imported OSM XML for a small area of Osaka (longitude 135.495–135.503, latitude 34.694–34.700). The graph had 882 nodes and 1,075 directed edges, including 823 edges with no reverse edge. The importer applied 12 of 40 turn relations and counted 28 skipped. In one case, applying the turn restriction replaced the direct two-edge path with a 40-edge detour. Adding an arrival direction produced a 42-edge path. Travel times assume 30 km/h and round each edge to whole seconds. Access conditions and vehicle-specific restrictions have partial coverage. On-site left-side stopping remains unverified. [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright)

  To check the same turn-restricted segment from a saved XML extract, run:

  ```bash
  python -m src.road_network.osm_pilot /tmp/osaka.osm 13542324364 1666930354 > /tmp/osaka-network.json
  python -m src.road_network.matrix /tmp/osaka-network.json
  ```

  In this extract, the outbound route is 844 m and 105 seconds. The matrix CLI returns exit code 1 because the return route is unreachable.

- Added `skipped_restriction_reasons` to the OSM import output. The 28 skips in Osaka comprised 17 unsupported via-way restrictions and 11 cases with no matching combination of directed edges. Ten involved one via way, six involved two, and one involved three.
- The road matrix accepts `forbidden_sequences` of four or more consecutive nodes. A synthetic test confirms that the detour depends on the approach.
- The OSM XML importer converts `no_*` restrictions into `forbidden_sequences` when a unique directed path follows each via way end to end in relation order, including a unique entry and exit. It skips via ways with repeated nodes and via-way `only_*` restrictions. Synthetic tests cover reverse one-way travel, multiple via ways, approach-dependent routing, direction mismatches and ambiguous entries. The Osaka counts predate this change and have not been recalculated.
- Via-way `only_*` restrictions now block other exits at each junction after entry. Synthetic tests cover intermediate exits, a different approach and multiple permitted exits sharing an approach.
- The saved Osaka OSM XML yielded 23 of 40 restrictions both before and after this change. All 17 via-way restrictions were `no_u_turn`, of which 11 were imported. Overall, 11 lacked a directed match, three had unsupported members and three had unsupported or missing via geometry. The route from 13542324364 to 1666930354 remained 40 edges long. The extract could not validate via-way `only_*` restrictions. [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright)
- Fixed U-turn restrictions between distinct ways at a junction. The saved Osaka extract now yields 25 of 40 restrictions. Twelve reference absent ways and three lack entry and exit members. The test route still spans 40 edges. Synthetic data verified left-side arrivals. On-site parking eligibility remains unverified. [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright)
