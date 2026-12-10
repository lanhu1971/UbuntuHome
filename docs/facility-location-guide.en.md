# Facility location optimization guide

[日本語](facility-location-guide.md) · English

Run two examples with synthetic data: a single-echelon **candidate site → customer** model and a two-echelon **factory → distribution center (DC) → customer** model. Excel, PostgreSQL, and a Google API key are unnecessary.

See the [facility location formulations](design.en.md#facility-location-model-v030) for the equations and their implementation.

## 1. Open the project in VS Code

Open the repository using **File → Open Folder**, then choose **Terminal → New Terminal**. Run the following from the repository root. The setup reuses the existing `.venv` if present.

```bash
cd /home/lanhu/workspace/scm-optimization
test -d .venv || python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
scm_output=$(mktemp -d /tmp/scm-facility.XXXXXX)
printf '%s\n' "$scm_output"
```

Keep using the same terminal. `scm_output` locates the temporary directory for this run.

## 2. Example 1: Single-echelon facility location

Open the [single-echelon JSON fixture](../tests/fixtures/facility_scenario.json). It has two candidates, `west` and `east`, and customer demands of 4 and 3.

| Input field | Meaning |
| --- | --- |
| `facilities` | Unique string IDs, capacities, and fixed opening costs |
| `customers` | Unique string IDs and positive integer demands |
| `unit_transport_cost` | Cost per demand unit for every customer–facility pair |
| `p` | Number of sites to open in P-median mode |

Open `src/FacLoca/facility_location.py` in VS Code and select **Run Python File** to run the bundled capacitated example without arguments. The terminal shows a Japanese summary and the path to its temporary log. You can use `--log` to save subsequent runs to a new file.

P-median fixes the number of open sites and minimizes transport cost. The capacitated model minimizes transport plus fixed costs subject to site capacities. Both allocate each customer's full demand to one open site.

```bash
python -m src.FacLoca.facility_location tests/fixtures/facility_scenario.json --mode p-median > "$scm_output/p-median.json"
python -m src.FacLoca.facility_location tests/fixtures/facility_scenario.json --mode capacitated > "$scm_output/capacitated.json"
code --reuse-window "$scm_output/p-median.json" "$scm_output/capacitated.json"
```

| Mode | Open sites and assignments | Transport | Fixed | Total |
| --- | --- | ---: | ---: | ---: |
| P-median (`p=1`) | `east` serves both customers, demand 7 | 26 | 0 | 26 |
| Capacitated | `west` serves A (4) and `east` serves B (3) | 10 | 10 | 20 |

Check for `OPTIMAL` in `status`, selected sites in `facilities`, and customer assignments in `assignments`. In capacitated mode, `assigned_demand` should stay within `capacity`. P-median reports zero fixed cost because it omits fixed cost from its objective.

## 3. Example 2: Two-echelon facility location

Open the [network JSON fixture](../tests/fixtures/two_echelon_scenario.json). It has three factories, three DCs, and two customers with demands of 7 and 3. The model jointly determines opening decisions and flows on both legs. Customers can receive shipments from several DCs.

| Input field | Meaning |
| --- | --- |
| `factories` | Factory IDs, production capacities, and fixed costs |
| `distribution_centers` | DC IDs, fixed costs, and optional capacity. Total demand is the default capacity bound. |
| `customers` | Customer IDs and demand |
| `inbound_unit_cost` | Unit cost for every factory–DC pair |
| `outbound_unit_cost` | Unit cost for every DC–customer pair |

```bash
python -m src.FacLoca.scm_solver_examples network tests/fixtures/two_echelon_scenario.json > "$scm_output/facility-network-result.json"
code --reuse-window "$scm_output/facility-network-result.json"
```

| Site type | Open | Closed |
| --- | --- | --- |
| Factory | `f1`, `f2` | `f3` |
| DC | `dc1`, `dc2` | `dc3` |

- Expect `status: OPTIMAL` and a `total_cost` of **51**. The breakdown is factory fixed 22, DC fixed 7, inbound transport 10, and outbound transport 12.
- `inbound` shows 6 from `f1 → dc1` and 4 from `f2 → dc2`.
- `outbound` shows 6 from `dc1 → a`, 1 from `dc2 → a`, and 3 from `dc2 → b`. Each DC balances inbound and outbound, and customer demand is fully met.

The Excel reference's **2,193,900** total belongs to a different scenario. Reproduction remains unverified without its original fixed costs, capacities, and transport rates.

## 4. Run your own scenarios

Copy the fixtures before editing. Use consistent currency units for fixed and transport costs. Update the cost matrices when adding or removing sites or customers. Single-echelon demands, capacities, and costs are integers.

```bash
cp tests/fixtures/facility_scenario.json "$scm_output/my-facilities.json"
cp tests/fixtures/two_echelon_scenario.json "$scm_output/my-network.json"
code --reuse-window "$scm_output/my-facilities.json" "$scm_output/my-network.json"
```

Save the edits and rerun. Use `--mode p-median` in the first command if you want a fixed facility count.

```bash
python -m src.FacLoca.facility_location "$scm_output/my-facilities.json" --mode capacitated > "$scm_output/my-facilities-result.json"
python -m src.FacLoca.scm_solver_examples network "$scm_output/my-network.json" > "$scm_output/my-network-result.json"
code --reuse-window "$scm_output/my-facilities-result.json" "$scm_output/my-network-result.json"
```

`OPTIMAL` means optimality was proven. `FEASIBLE` means a feasible solution was found with unproven optimality. For `INFEASIBLE`, check whether capacities can cover demand, including the one-facility-per-customer rule in the single-echelon model. The default search limit is 10 seconds. Override it with an option such as `--time-limit 60`.

### Compare a baseline and a consolidation scenario

Compare the synthetic baseline with an alternative that removes the west site and consolidates demand at the east site. Keep customer IDs and demand identical and use consistent cost units.

```bash
python -m src.FacLoca.compare_scenarios tests/fixtures/facility_scenario.json tests/fixtures/facility_consolidation.json
```

`cost_change` is **alternative minus baseline**. Total cost rises from 20 to 32, a change of **+12** (+16 transport and −4 fixed). Customer A’s four demand units move from west to east. `both_optimal: true` indicates that both solutions are proven optimal. If either scenario has no available solution, `comparison` is `null`.

### Inspect demand allocation in QGIS

Provide WGS 84 longitude `lon` and latitude `lat` for every candidate facility and customer. The synthetic fixtures include coordinates. Choose new output directories under an existing parent.

```bash
python -m src.FacLoca.export_allocations tests/fixtures/facility_scenario.json "$scm_output/baseline-gis"
python -m src.FacLoca.export_allocations tests/fixtures/facility_consolidation.json "$scm_output/consolidation-gis"
```

Load `facilities.geojson` (candidates and opening status), `customers.geojson` (customers and assigned sites), and `allocations.geojson` (straight allocation links) as vector layers. Lines represent demand allocation. For co-located facilities and customers, check the assigned site in the customer layer.

### Hand facility allocations to delivery planning

Convert single-echelon allocations into per-depot scenarios for the existing VRPTW solver. The [synthetic routing data](../tests/fixtures/facility_routing.json) includes service windows and durations, vehicles by facility, node order, and directed distance and travel-time matrices. This requires no external API or database connection.

```bash
python -m src.FacLoca.to_delivery tests/fixtures/facility_scenario.json tests/fixtures/facility_routing.json "$scm_output/delivery-inputs"
python -m src.delivery.delivery_plan solve "$scm_output/delivery-inputs/depot-1.json" "$scm_output/west-plan"
python -m src.delivery.delivery_plan solve "$scm_output/delivery-inputs/depot-2.json" "$scm_output/east-plan"
```

`manifest.json` maps facilities to scenario files. In the baseline, `depot-1.json` is west (customer A) and `depot-2.json` is east (customer B). Open each plan’s `report.html` to verify loads of 4/5 and 3/7 and that both windows are met. The combined distance is 7.0 km and driving time is 14 minutes. Consolidation produces one input for the east depot and one vehicle serves both customers.

## 5. Run the tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -p 'test_facility_location.py' -v
PYTHONPATH=src python -m unittest discover -s tests -p 'test_scm_solver_examples.py' -v
```

Expect four single-echelon tests and three tests for the network and reference profit LP to pass. Copy temporary results to permanent storage when needed. Keep production data outside Git.

### Reference: Excel shipment-profit LP

```bash
python -m src.FacLoca.scm_solver_examples shipment
```

Expect `OPTIMAL`, roughly 30 units for Store A and 20 for Store B, and maximum profit of 7,200. Displayed quantities can differ slightly from integers due to floating-point rounding.
