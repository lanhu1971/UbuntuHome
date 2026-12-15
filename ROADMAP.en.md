# Development roadmap

[日本語](ROADMAP.md) · English

STEP 6 is underway. The [local web preview](README.en.md) covers route visualization, schedules, KPIs, plan comparison and single-stage and two-echelon facility location. Users can select start and return depots per vehicle, choose stops, edit time windows, demand, vehicle capacity and costs, and recalculate both plans. Users can add vehicles, depots and stops on the road network. Address editing, Google Maps selection and address lookup are available. Database administration and AI integration remain pending. The two-echelon editor recalculates shipment flows and costs after changes to capacities, fixed shipments and customer demands.

| Step | Goal | Scope |
| --- | --- | --- |
| 1 · v0.1.0 | Development environment and delivery optimization | Python, PostgreSQL/PostGIS, Google Routes API, CVRP, VRPTW, and GitHub. Use the tagged version as the regression baseline. |
| 2 · v0.2.0 | Delivery plan visualization | Route map, vehicle schedules with arrival, waiting, and service times, Gantt chart, distance/time/utilization totals, PostgreSQL persistence, and QGIS integration |
| 3 · v0.3.0 | Facility location optimization | Facility Location Problem, P-Median, capacitated facility location, service areas, demand allocation, facility and transport costs, consolidation scenarios, and delivery plan integration |
| 4 · v0.4.0 | Advanced delivery optimization | Multi-depot VRP, heterogeneous fleets, vehicle-specific constraints, advanced VRPTW, pickup and delivery, fixed and variable vehicle costs, and plan comparison |
| 5 · v0.5.0 | Road network optimization | Left-side parking or servicing, U-turn restrictions, one-way streets, turn constraints, directed networks, network integration with VRP, and evaluation of Google Routes API, OSM, OSRM, and pgRouting |
| 6 · v1.0.0 | Integrated SCM web system | Web UI, GIS, database administration, optimization, scenario management, KPI dashboard, AI agent integration, and decision support |

## v0.4.0 development plan

1. Add multi-depot routing with heterogeneous vehicles and verify endpoints and capacities.
2. Add vehicle-specific shifts, costs and delivery constraints, and pickup-and-delivery constraints.
3. Compare plans on synthetic scenarios and verify CLI, reporting, and persistence compatibility.

## v0.3.0 development plan

1. Implement and verify site selection and demand allocation with P-median and capacitated facility location on synthetic data.
   Also verify binary opening decisions, continuous shipments, and DC flow balance in a synthetic two-echelon model.
2. Compare consolidation scenarios with different site costs, capacities, and transport costs.
3. Make allocations visible in QGIS and verify their handoff to delivery planning and the reproduction steps.

## v0.2.0 development plan

1. Verify existing features with read-only database access, PostGIS CVRP, synthetic VRPTW, and mocked Google matrices. Obtain approval for any necessary live API checks.
2. Preserve the existing CLI while defining structured route order, time, distance, and capacity outputs. Specify map accuracy, time calculations, persistence, licensing, and QGIS format. [Design and test specification](docs/design.en.md)
3. Implement the result model, explicit export, schedule, Gantt chart, map, database migration, and QGIS integration.
4. Test totals, infeasible cases, persistence failures and retries, display behavior, disposable database migrations, and legacy CLI commands.
5. Document reproduction steps, known limitations, and test outcomes. Review the changes and obtain approval before committing, pushing, and publishing the tag.

### Completion criteria

- One plan produces a stop map, vehicle schedules with arrival, waiting and service times, a Gantt chart, and distance, driving time, and utilization. Label straight segments clearly.
- PostgreSQL reload preserves stop order and summary values. Failed writes leave no partial plan.
- QGIS reads the WGS 84 stop and route layers and exposes vehicle and sequence attributes.
- Synthetic functional and regression tests and disposable database persistence tests pass. Document external map display and storage conditions and unverified operations.
- Update the documentation and changelog and tag the approved commit as `v0.2.0`. Begin facility location optimization (Step 3, v0.3.0) after user approval.
