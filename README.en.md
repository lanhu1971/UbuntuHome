# SCM Optimization System

[日本語](README.md) · English

This prototype finds delivery routes that respect vehicle capacity and delivery windows. It can compare routes optimized for road distance and driving time.

## STEP 6 · Local web preview (v1.0.0)

From the repository root with dependencies installed, run the command below and open [SCM Console](http://127.0.0.1:8765/) after the URL appears. The two solves take about 20 seconds. Stop with Ctrl+C.

```bash
python -m src.web
```

Open [English](http://127.0.0.1:8765/#en) or [日本語](http://127.0.0.1:8765/#ja). The language switch at the top right keeps the selected plan and vehicle. Custom names and downloaded JSON stay in their original language.

Switch between time and vehicle cost, select a vehicle to filter its route and stops, or download the selected plan as JSON. The default uses a synthetic street grid with 12 customers and 4 vehicles. No DB or map API is required. Use `--scenario tests/fixtures/delivery_objective_comparison.json` for a costed scenario, optionally with a matching `--road-network`. Use `--html /tmp/scm-preview.html` to create a standalone file at a new path. It contains both plans and stop coordinates.

For access from another computer on the same network, see [LAN access](docs/web-ui-quickstart.md#lan-access).

### Edit delivery inputs and recalculate

Open **Delivery inputs** on the local delivery dashboard. **Delivery center** sets the start and return depot for the entire fleet. The demo offers three centers (central, west and east). Override either endpoint per vehicle in **Vehicle settings**. Custom scenarios use their registered depots.

Select stops, change demand, service minutes or service start windows (HH:MM), and edit each vehicle's capacity, fixed cost and cost per driving minute. Pickup and delivery endpoints are selected together and their shipment quantity stays fixed.

- Choose **+ Vehicle**, enter a name and set the capacity, rates and depots in the table. Capacity and rates default to those of the first vehicle in the previous plan.
- Choose **+ Depot** or **+ Stop**, enter a name and select a blue point on the diagram or a location from the list. Set depot hours or the service start window. Assign the new depot to vehicles to use it. Edit demand and service time in the stop table.
- Add up to 100 items in total. Locations require unused points in a road network with coordinates. Matrix-only scenarios support vehicle additions. Recalculated plans retain additions without writing to the input file or database.

Select **Recalculate both plans**. OR-Tools solves for driving time and vehicle cost in about 20 seconds. Check the routes, KPIs and schedule, then reopen the inputs to try another selection. If no plan is found, the previous results and your edits stay visible. The server holds the latest eight successful runs in memory until restart. Open **Initial plan** to return to the startup conditions. Standalone HTML is read-only.

### Depot and stop addresses

In **Delivery inputs → Address and location**, choose a depot or stop and click **Edit address or location**. Enter the address manually, apply the change and recalculate both plans to show it in the schedule. Editing text alone leaves the routing point unchanged. Matrix-only scenarios allow address edits only.

With a georeferenced road network, select a point from the diagram or list. Alternatively, use **Choose on Google Maps** and click the map or use **Search address on Google**. Review the distance to the nearest available network point and click **Use road point** before applying. The synthetic demo grid covers only part of the Osaka area. Calculations use network points. The application does not store Google search results.

Map loads and searches may incur charges. Search sends the entered address to Google. Allow Maps JavaScript API on the browser key. For address search, also enable the [Geocoding API](https://developers.google.com/maps/documentation/javascript/geocoding) in the same project and allow it on the key.

### Google Maps

Choose **Google Maps** next to **Diagram** and **OpenStreetMap** to display planned routes directly on the delivery dashboard. **Directions & KML** opens the separate vehicle links and file downloads.

- **Open directions with stop names** opens the entire vehicle trip in a separate SCM tab. The list shows the depot, numbered stops and scheduled times even when Google Maps is unavailable. The embedded map uses planned geometry and may incur charges.
- Select **Print / Save PDF** in the trip tab to print the vehicle name, distance and full stop list with scheduled times from departure to return. The map is omitted. Choose Save as PDF in the browser print dialog to create a PDF.
- **Recalculate in Google Maps** sends coordinates to [Google Maps](https://developers.google.com/maps/documentation/urls/get-started) in groups of up to three intermediate stops. Google chooses its own place names and roads.
- **KML** saves the calculated geometry for one vehicle for import into My Maps. Missing road geometry falls back to straight lines.
- For automatic loading on selection, set `GOOGLE_MAPS_BROWSER_KEY` in the local `.env` and restart the server. Restrict this dedicated browser key to the APIs used (Maps JavaScript API and, for address search, Geocoding API) and `http://127.0.0.1:8765/*` (adjust for another port). The browser receives this key. The server never substitutes `GOOGLE_MAPS_API_KEY`. Manual entry is available without configuration. Map loads may incur charges. The diagram remains visible if loading fails.

### OpenStreetMap background

In the local server, select **OpenStreetMap** above any diagram to pan and zoom. The default diagram and standalone HTML work offline. Selecting the map requests the visible area from [OSM tiles](https://operations.osmfoundation.org/policies/tiles/) without sending the plan or names. The demo uses illustrative locations around Osaka. Assignment and shipment lines represent relationships, not road directions. For custom two-echelon inputs include numeric WGS 84 `lon` and `lat` on every factory, DC and customer. Without coordinates the diagram remains available. [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

### Facility location

Select [Facility location](http://127.0.0.1:8765/#facility-en) to switch between capacitated location and P-Median. Select an open site to filter customers, or download the full model result as JSON. The independent demo has five candidates and twelve customers. Change P-Median's site count from 1 to 5. For custom input, run `python -m src.web --facility tests/fixtures/facility_scenario.json`. Include coordinates, capacity, fixed costs, demands, the full unit transport cost matrix and `p`. Only the supplied `p` is solved for custom inputs.

### Two-echelon facility location

Open [Two-echelon](http://127.0.0.1:8765/#network-en) to see factory → DC → customer flows, site decisions, costs and shipment quantities. Filter details by DC, hide closed sites or download the complete result. The default example uses `tests/fixtures/two_echelon_scenario.json`. Supply another file of the same format with `python -m src.web --two-echelon path/to/scenario.json`. This tab is independent of the routing and single-stage inputs.

On the local server, open **Shipment and demand inputs**. Edit factory and DC capacities and customer demand. Leave **Fixed shipment** blank to optimize each site's total outbound quantity, or enter an exact amount (including zero). An empty DC capacity uses total demand. Quantities can be fractional. Total demand must be positive.

Select **Recalculate** to update the flow diagram, costs, shipment details and downloadable result. If no solution is found, the previous result and your edits remain visible. **Discard edits** restores the last solved inputs. **Restore initial inputs** loads the startup values for the next solve. Edits apply only to this page and are lost on reload.

## Development environment

| Item | Verified value |
| --- | --- |
| Latest tagged release | `v0.2.0` |
| OS | Ubuntu 24.04.4 LTS |
| Python | 3.12.3 |
| PostgreSQL | 16.15 |
| PostGIS | 3.4.2 |
| Development tools | VS Code, Codex CLI, and Claude Code are planned tools. Local installation status is unverified. |
| Main Python dependencies | OR-Tools 9.15.6755, SQLAlchemy 2.0.54, psycopg 3.3.6, requests 2.34.2, python-dotenv 1.2.4 |

See [requirements.txt](requirements.txt) for pinned versions. The live database schema and environment were checked on 2026-12-06.

## System architecture

```mermaid
flowchart LR
    DB["PostgreSQL / PostGIS"] -->|"Stops, demand, capacity, windows"| PY["Python"]
    DB -->|"ST_Distance matrix"| PY
    PY -->|"Stop coordinates"| API["Google Routes API"]
    API -->|"Road distance (m), driving time (s)"| PY
    PY -->|"Matrices and constraints"| SOLVER["OR-Tools Routing"]
    SOLVER --> CLI["Routes and totals on standard output"]
```

`solve_vrp.py` uses PostGIS geodesic distances. The Google matrix workflow holds road costs in memory. The v0.2.0 delivery report uses independently supplied matrices.

## Repository layout

[Markdown file index and proposed organization of AI instructions](docs/markdown-files.en.md)

| Path | Purpose |
| --- | --- |
| `src/integrations/` | Google API clients and shared database access |
| `src/Vrp/` | Step 1 CVRP and VRPTW |
| `src/delivery/` | Step 2 delivery planning, persistence, and reports |
| `src/FacLoca/` | Step 3 single- and two-echelon facility location |
| `sql/` | Initial schema, sample data, and migrations |
| `tests/` | Automated tests and synthetic fixtures |
| `data/` | QGIS and Google Maps sample artifacts |
| `docs/` | Design, test specification, and development log |
| `test_db.py`, `requirements.txt` | Database connection check and pinned Python dependencies |

Git ignores local `.env`, `.venv/`, `sql/backup/`, and Python caches. Keep customer data and production outputs outside Git.

Routing uses the integrations package. Delivery planning uses the VRPTW solver and shared database access. Facility location uses OR-Tools and JSON inputs independently of the other packages. Use the `python -m src.…` commands below from the repository root.

VS Code’s **Run Python File** can launch files such as `src/Vrp/solve_vrptw.py` directly. For commands that require an input file or mode, pass the arguments below in the integrated terminal.

Launching `src/FacLoca/facility_location.py` without arguments runs the bundled synthetic capacitated example. The terminal prints a Japanese summary and its log path on standard error. JSON remains on standard output. Logs are saved in a temporary directory by default. Use `--log /path/to/result.log` with a scenario and mode to choose a new file.

## Live database schema

The following `public` tables were inspected using read-only access. Columns are required unless marked nullable.

| Table | Columns |
| --- | --- |
| `depots` | `depot_id` serial PK, `depot_name` varchar(100), nullable `address` varchar(255), `location` geography(Point, 4326) |
| `customers` | `customer_id` serial PK, `customer_name` varchar(100), nullable `address` varchar(255), integer `demand` and `service_time` default 0, `location` geography(Point, 4326), integer `tw_start` default 480 and `tw_end` default 1020 |
| `vehicles` | `vehicle_id` serial PK, `vehicle_name` varchar(100), integer `capacity`, integer foreign keys `start_depot_id` and `end_depot_id` |

Primary keys use B-tree indexes and sequence-backed IDs. `idx_depots_location` and `idx_customers_location` are GiST indexes. The WGS 84 coordinates use longitude from `ST_X` and latitude from `ST_Y`. Both vehicle foreign keys reference `depots(depot_id)`. The `customers_time_window_check` constraint is `tw_start >= 0 AND tw_end <= 1440 AND tw_start <= tw_end`. Windows are measured in minutes after midnight and service times in minutes.

```mermaid
erDiagram
    DEPOTS ||..o{ VEHICLES : "departure depot"
    DEPOTS ||..o{ VEHICLES : "return depot"
    DEPOTS {
        integer depot_id PK
        varchar depot_name
        varchar address
        geography location
    }
    CUSTOMERS {
        integer customer_id PK
        varchar customer_name
        varchar address
        integer demand
        integer service_time
        geography location
        integer tw_start
        integer tw_end
    }
    VEHICLES {
        integer vehicle_id PK
        varchar vehicle_name
        integer capacity
        integer start_depot_id FK
        integer end_depot_id FK
    }
```

The [initial schema](sql/create_tables.sql) needs the PostGIS extension and the time-window additions below to support VRPTW on a new database.

## Setup

Run these commands from the repository root.

```bash
sudo apt install python3-venv postgresql postgresql-16-postgis-3
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

Use a fresh disposable database and a new role for the examples below. To inspect an existing database, configure the connection and use read-only access. Run setup and seeding only on the sandbox.

```bash
sudo systemctl start postgresql
sudo -u postgres createuser --pwprompt scm_app
sudo -u postgres createdb --owner=scm_app scm_sandbox
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d scm_sandbox -c 'CREATE EXTENSION postgis;'
psql -X -v ON_ERROR_STOP=1 -h localhost -U scm_app -d scm_sandbox -f sql/create_tables.sql
```

Add VRPTW columns and the constraint to the new sandbox.

```bash
psql -X -v ON_ERROR_STOP=1 -h localhost -U scm_app -d scm_sandbox <<'SQL'
ALTER TABLE public.customers
    ADD COLUMN tw_start integer NOT NULL DEFAULT 480,
    ADD COLUMN tw_end integer NOT NULL DEFAULT 1020,
    ADD CONSTRAINT customers_time_window_check
        CHECK (tw_start >= 0 AND tw_end <= 1440 AND tw_start <= tw_end);
SQL
```

Seed the sandbox only when demo data is needed. The script uses `TRUNCATE ... RESTART IDENTITY CASCADE`, which removes rows and can affect tables with referencing foreign keys. It adds one depot, five customers, and two vehicles. Customers receive the default windows when the columns above are present.

```bash
psql -X -v ON_ERROR_STOP=1 --single-transaction -h localhost -U scm_app -d scm_sandbox -f sql/insert_sample_data.sql
```

Set connection variables in a local `.env` at the project root. Fill in blank values locally and restrict file permissions with `chmod 600 .env`.

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=scm_sandbox
DB_USER=scm_app
DB_PASSWORD=
GOOGLE_MAPS_API_KEY=
```

## Google Routes API

Set up billing, enable Routes API in Google Cloud, and use a restricted key in `GOOGLE_MAPS_API_KEY`. The road matrix uses `computeRouteMatrix` with `DRIVE` and `TRAFFIC_UNAWARE`. It fills a directed matrix by origin and destination indices, sets diagonal cells to zero, and rounds fractional seconds up.

For <i>n</i> locations including the depot, each request contains <i>n</i><sup>2</sup> elements. This implementation accepts 2–25 locations and at most 625 elements. Check the element count and authorization to transmit coordinates before answering `yes`. Running `src.integrations.test_google_routes` sends a request for one fixed pair without prompting. Use the dedicated test suite for routine checks. [Google Routes API documentation](https://developers.google.com/maps/documentation/routes/compute_route_matrix)

## CVRP and VRPTW models

Let node 0 be the depot, <i>i</i> and <i>j</i> be node indices, <i>k</i> be the vehicle index, and <i>x</i><sub>ijk</sub> = 1 when vehicle <i>k</i> uses edge <i>i</i> to <i>j</i>. Demand is <i>q</i><sub>i</sub>, capacity is <i>Q</i><sub>k</sub>, and edge cost is <i>c</i><sub>ij</sub>.

```math
\min \sum_{k,i,j} c_{ij}x_{ijk}
```

Every customer has one outgoing edge across all vehicles. Each vehicle conserves flow at customers and starts and returns at the depot. The OR-Tools RoutingModel excludes disconnected subtours. The Capacity dimension requires the total demand assigned to each vehicle to be at most <i>Q</i><sub>k</sub>.

- **CVRP** uses rounded geodesic distance in meters in the PostGIS variant. The comparison variant uses the same Google matrix to minimize road distance in meters and driving time in seconds in separate runs.
- **VRPTW** uses edge driving time rounded up to minutes as the objective cost. Service at customer <i>i</i> starts at time <i>T</i><sub>i</sub> within its window [<i>a</i><sub>i</sub>, <i>b</i><sub>i</sub>]. For each selected edge, the next service start equals the current start plus service duration, driving time, and up to 540 minutes of waiting. Each vehicle departs and returns between 08:00 and 17:00. The Time dimension finalizer minimizes start and end times. The objective is total driving time.

CVRP uses a 5-second search limit and VRPTW uses 10 seconds. Both use Guided Local Search, so optimality is unproven. The PostGIS variant uses the depot with the smallest ID. The Google matrix workflows require one depot, and the comparison and VRPTW workflows require depot ID 1 at both ends.

## Running the tools

Activate the virtual environment and run from the repository root.

| Command | Purpose | External API |
| --- | --- | --- |
| `python test_db.py` | Check PostgreSQL and PostGIS connectivity | None |
| `python -m src.Vrp.solve_vrp` | Solve CVRP using PostGIS distances | None |
| `python -m src.integrations.google_matrix` | Print the road distance and time matrices | On `yes` |
| `python -m src.Vrp.compare_vrp` | Compare minimum distance and minimum driving time | One matrix request on `yes` |
| `python -m src.Vrp.solve_vrptw` | Minimize driving time subject to capacity and windows | On `yes` |
| `python -m src.integrations.test_google_routes` | Check connectivity for one fixed pair | Immediate request |

## v0.2.0 delivery plan report

Solve VRPTW with independently produced matrices that you have permission to store and display. The fixture uses synthetic data. HTML and GeoJSON generation needs no API key or database connection.

```bash
scm_report_dir=$(mktemp -d)
python -m src.delivery.delivery_plan solve tests/fixtures/delivery_scenario.json "$scm_report_dir/plan"
```

- Open `report.html` for a stop-order diagram, per-vehicle schedule, driving/waiting/service Gantt chart, distance, time, and capacity utilization.
- Both `solve` and `export` write `delivery.kml` locally. To display it in Google My Maps, upload it to Drive and select **Import → Google Drive** in a layer. Check permission to share stop names and coordinates before uploading. Points show visit order and arrival time. Lines follow the same geometry as GeoJSON. The exporter makes no Google API calls.
- Add `stops.geojson` and `routes.geojson` as vector layers in QGIS. QGIS 3.34.4 was verified. Use **Layer → Add Layer → Add Vector Layer** and inspect vehicle IDs and stop order in the attribute tables. Geometry uses WGS 84 (EPSG:4326) and follows road geometry when available, otherwise connecting stops with straight segments.
- `plan.json` uses the same structure as stored plans. Specify a new destination under an existing directory. Keep real delivery data outside Git.

The JSON `nodes` array starts with depot ID 1 and has unique customer IDs. The `vehicles` entries identify departure and return depots. Supply square `distance_m` and `duration_s` matrices in node order with zero diagonals. Distances are in meters, driving times in seconds, and windows and service times in minutes. Set `input_source` to `independent` for an independently produced matrix with appropriate rights. Check the applicable terms before reusing external data. [Google Routes API policies](https://developers.google.com/maps/documentation/routes/policies)

### Saving and exporting with PostgreSQL

Apply the migration to a fresh test database and point `.env` at it. Obtain separate approval before applying it to an existing database. Saving requires INSERT and SELECT on `public.delivery_plans`. Exporting requires SELECT.

```bash
psql -X -v ON_ERROR_STOP=1 -h localhost -U scm_app -d scm_sandbox -f sql/migrations/002_delivery_plans.sql
python -m src.delivery.delivery_plan solve tests/fixtures/delivery_scenario.json "$scm_report_dir/saved" --save
```

Re-export the plan by replacing `PLAN_ID` with its printed ID.

```bash
python -m src.delivery.delivery_plan export PLAN_ID "$scm_report_dir/reloaded"
```

Identical plan contents produce the same plan ID. The transactional save avoids duplicate rows for that ID.

## v0.5.0 road network (in development)

Generate directed road distance and driving-time matrices with prohibited turns and optional U-turn bans. Matrix order follows `stop_nodes`. Unreachable entries are `null` and listed by zero-based row and column in `unreachable_pairs`.

```bash
python -m src.road_network.matrix tests/fixtures/road_network.json
```

Map delivery stops to their road nodes with `road_node_id` and pass `--road-network` to calculate delivery routes with the generated matrices. The synthetic round trip is 1,000 m. Unreachable arcs are excluded, so the planner can still solve a feasible route using the remaining arcs. With road node coordinates, HTML and GeoJSON show the network path. Without coordinates, they show straight segments between stops.

```bash
scm_road_dir=$(mktemp -d)
python -m src.delivery.delivery_plan solve tests/fixtures/road_delivery_scenario.json "$scm_road_dir/plan" \
  --road-network tests/fixtures/road_network.json
```

To restrict arrival direction, provide the destination and permitted predecessor road nodes, for example `stop_approaches: {"east": ["detour"]}`. For left-side delivery, use approach directions confirmed as usable at the site.

See the [real-world road data and routing engine comparison](docs/design.en.md#real-world-road-data-and-routing-engine-comparison).

## v0.4.0 multi-depot delivery planning (in development)

Add `depot_ids` to the delivery input JSON to set departure and return depots and capacities per vehicle. Set each depot’s operating window in `nodes`. Set an optional vehicle `shift: [start, end]` in minutes after midnight and an optional customer `allowed_vehicle_ids` list.

```bash
scm_multi_dir=$(mktemp -d)
python -m src.delivery.delivery_plan solve tests/fixtures/multi_depot_scenario.json "$scm_multi_dir/plan"
```

Set `objective` to `vehicle_cost` and supply `fixed_cost` and `cost_per_driving_minute` for every vehicle in the same minor currency unit. The plan JSON includes cost breakdowns and the HTML report shows the total.

Add pairs such as `{"pickup_id": 2, "delivery_id": 3, "quantity": 4}` to `pickup_deliveries`. Set `demand` to zero at both endpoints. The plan JSON includes `load_after` for each stop.

Compare driving-time and vehicle-cost objectives with the same vehicles, customers, and constraints. Both plans use the same cost rates for evaluation, and the JSON shows differences in distance, time, and cost.

```bash
python -m src.delivery.compare_plans tests/fixtures/delivery_objective_comparison.json
```

## v0.3.0 facility location optimization (in development)

[Step-by-step facility location guide for VS Code](docs/facility-location-guide.en.md)

Select facilities and allocate customers from a synthetic scenario. The CLI writes JSON to standard output and needs no database or external API.

```bash
python -m src.FacLoca.facility_location tests/fixtures/facility_scenario.json --mode p-median
python -m src.FacLoca.facility_location tests/fixtures/facility_scenario.json --mode capacitated
```

`p-median` opens exactly `p` facilities and minimizes demand-weighted transport costs. `capacitated` minimizes transport and fixed opening costs subject to site capacities. See the [facility location model](docs/design.en.md#facility-location-model-v030) for details.

### Two-echelon facility location

The OR-Tools SCIP backend jointly selects which factories and DCs open and how much to ship on each leg. Opening decisions are binary, flows are continuous, and customers can receive shipments from multiple DCs.

```bash
python -m src.FacLoca.scm_solver_examples network tests/fixtures/two_echelon_scenario.json
```

The synthetic optimum is 51, consisting of 22 in factory fixed costs, 7 in DC fixed costs, 10 in inbound transport, and 12 in outbound transport. The reported optimum for the Excel reference with six factories, three DCs, and three customers remains unverified because its cost and capacity tables were unavailable. [Two-echelon facility location model](docs/design.en.md#two-echelon-facility-location-model)

### Facility Location Problem formulations

**Single echelon (candidate sites → customers)**<br>
Let <i>q</i><sub>i</sub> be customer <i>i</i>'s demand, <i>c</i><sub>ij</sub> the unit transport cost from site <i>j</i> to customer <i>i</i>, <i>f</i><sub>j</sub> the opening cost, and <i>Q</i><sub>j</sub> the site capacity. Binary variables <i>y</i><sub>j</sub> and <i>x</i><sub>ij</sub> represent opening a site and assigning a customer. The common constraints ∑<sub>j</sub> <i>x</i><sub>ij</sub> = 1 and <i>x</i><sub>ij</sub> ≤ <i>y</i><sub>j</sub> assign each customer's entire demand to one open facility.

```math
\begin{aligned}
\text{P-median:}\quad &\min \sum_{i,j} q_i c_{ij}x_{ij},\\
&\sum_j y_j = p,\\
\text{Capacitated:}\quad &\min \left(\sum_{i,j} q_i c_{ij}x_{ij}+\sum_j f_j y_j\right),\\
&\sum_i q_i x_{ij} \le Q_j y_j \quad \forall j.
\end{aligned}
```

P-median fixes the number of open sites at <i>p</i>. The capacitated model jointly chooses the sites and assignments within capacity. Both use OR-Tools CP-SAT. [Single-echelon model details](docs/design.en.md#facility-location-model-v030)

**Two echelons (factories → DCs → customers)**<br>
Binary variables <i>u</i><sub>i</sub>, <i>v</i><sub>j</sub> indicate whether factory <i>i</i> and DC <i>j</i> open. Nonnegative continuous variables <i>x</i><sub>ij</sub>, <i>z</i><sub>jk</sub> represent shipments from factory to DC and from DC to customer <i>k</i>. <i>F</i><sub>i</sub>, <i>G</i><sub>j</sub> are fixed opening costs and <i>a</i><sub>ij</sub>, <i>b</i><sub>jk</sub> are unit transport costs on each leg.

```math
\begin{aligned}
\min & \Bigl( \sum_{i\in I} F_i u_i + \sum_{j\in J} G_j v_j\\
&{}+ \sum_{i\in I}\sum_{j\in J} a_{ij}x_{ij} + \sum_{j\in J}\sum_{k\in K} b_{jk}z_{jk} \Bigr)
\end{aligned}
```

```math
\begin{aligned}
\sum_j x_{ij} &\le A_i u_i && \forall i,\\
\sum_j z_{jk} &= d_k && \forall k,\\
\sum_i x_{ij} &= \sum_k z_{jk} && \forall j,\\
\sum_k z_{jk} &\le B_j v_j && \forall j.
\end{aligned}
```

The constraints enforce factory capacity <i>A</i><sub>i</sub>, exact customer demand <i>d</i><sub>k</sub>, DC flow balance, and effective DC capacity <i>B</i><sub>j</sub>, respectively. When DC capacity is unspecified, <i>B</i><sub>j</sub> is total demand. Multiple DCs can serve the same customer. This mixed-integer linear program uses OR-Tools SCIP. [Two-echelon model details](docs/design.en.md#two-echelon-facility-location-model)

## Testing

Routine checks run without a live API request.

```bash
python -m pip check
python -m compileall -q test_db.py src
PGOPTIONS='-c default_transaction_read_only=on' python test_db.py
PGOPTIONS='-c default_transaction_read_only=on' python -m src.Vrp.solve_vrp
printf 'no\n' | PGOPTIONS='-c default_transaction_read_only=on' python -m src.Vrp.solve_vrptw
```

The last command reads input and cancels at the billing prompt. Answering `no` also checks input loading for the comparison and matrix programs. Review outputs before sharing, since they can include database and role names or stop names. Use a synthetic matrix to test `solve_vrptw()` and mock `requests.post` to test matrix handling.

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

To include the database persistence test, migrate a dedicated empty test database with `002_delivery_plans.sql` and set `SCM_TEST_DATABASE_URL` only for the test run. The persistence test inserts data.

## Git and GitHub

The default working branch is `main`. Published tags include `v0.1.0` and `v0.2.0`. Check `git status -sb` and `git log -5 --oneline`, then use `git fetch origin` when a remote comparison is needed. Review the diff, staged paths, and secret exclusions. After approval, stage explicit paths and review `git diff --cached` before committing. After `git push origin main`, compare `git ls-remote origin refs/heads/main` to the local commit ID. Preserve existing tags and use normal pushes. [GitHub repository](https://github.com/lanhu1971/UbuntuHome)

Maintain Japanese and English documentation together. Update both versions in the same change when modifying setup, behavior, milestones, or release notes. Keep sibling language links current and publish both versions to GitHub after review and approval.

## Roadmap

| Step | Version | Goal |
| --- | --- | --- |
| 1 | v0.1.0 | Development environment and delivery optimization |
| 2 | v0.2.0 | Delivery plan visualization |
| 3 | v0.3.0 | Facility location optimization |
| 4 | v0.4.0 | Advanced delivery optimization |
| 5 | v0.5.0 | Road network optimization |
| 6 | v1.0.0 | Integrated SCM web system |

See the [roadmap](ROADMAP.en.md), [changelog](CHANGELOG.en.md), [design and test specification](docs/design.en.md), and [development log](docs/development-log.en.md). For agent workflows, see the [SCM skill](SKILL.en.md), [Codex instructions](AGENTS.en.md), and [Claude Code instructions](CLAUDE.en.md).
