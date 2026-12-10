# 拠点配置最適化の利用手順

日本語 · [English](facility-location-guide.en.md)

この手順では、合成データで単段階の**候補拠点→顧客**と、二段階の**工場→DC（配送センター）→顧客**を計算します。実行に Excel、PostgreSQL、Google API キーは不要です。

数式と実装の対応は[拠点配置最適化の数理モデル](design.md#拠点配置モデルv030)を参照してください。

## 1. VS Code と Python の準備

VS Code の「ファイル」→「フォルダーを開く」で SCM リポジトリを開きます。「ターミナル」→「新しいターミナル」を選び、リポジトリのルートで次を実行します。既存の `.venv` がある場合は作成を省略します。

```bash
cd /home/lanhu/workspace/scm-optimization
test -d .venv || python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
scm_output=$(mktemp -d /tmp/scm-facility.XXXXXX)
printf '%s\n' "$scm_output"
```

以下は同じターミナルで実行します。`scm_output` は今回の JSON を保存する一時フォルダーです。

## 2. 計算例1　単段階の拠点配置

[単段階の入力 JSON](../tests/fixtures/facility_scenario.json) を開きます。候補は `west` と `east`、顧客需要は `customer-a` が4、`customer-b` が3です。

| 入力項目 | 設定内容 |
| --- | --- |
| `facilities` | 候補の一意な文字列 ID、容量 `capacity`、固定費 `fixed_cost` |
| `customers` | 顧客の一意な文字列 ID、正の整数需要 `demand` |
| `unit_transport_cost` | 顧客 × 候補拠点すべての単位需要あたり輸送費 |
| `p` | P-Median で開設する拠点数 |

VS Code で `src/FacLoca/facility_location.py` を開き、「Python ファイルを実行」を選ぶと、引数なしで容量制約付きの合成例が動きます。 結果の要約と一時フォルダーのログ保存先がターミナルに表示されます。再計算時は `--log` で新しいログファイルを指定できます。

同じ入力を2通りの条件で計算します。P-Median は開設数を固定し、輸送費を最小化します。容量制約付きモデルは拠点容量の範囲で、輸送費と固定費の合計を最小化します。いずれも各顧客の全需要を一つの開設拠点に割り当てます。

```bash
python -m src.FacLoca.facility_location tests/fixtures/facility_scenario.json --mode p-median > "$scm_output/p-median.json"
python -m src.FacLoca.facility_location tests/fixtures/facility_scenario.json --mode capacitated > "$scm_output/capacitated.json"
code --reuse-window "$scm_output/p-median.json" "$scm_output/capacitated.json"
```

| モード | 開設拠点と顧客の割り当て | 輸送費 | 固定費 | 総費用 |
| --- | --- | ---: | ---: | ---: |
| P-Median（`p=1`） | `east` に両顧客、需要合計7 | 26 | 0 | 26 |
| 容量制約付き | `west` に A の4、`east` に B の3 | 10 | 10 | 20 |

JSON の `status` が `OPTIMAL`、`facilities` に選ばれた拠点、`assignments` に顧客ごとの割り当てが出ることを確認します。容量制約付きでは、`assigned_demand` が `capacity` 以下であることも確認します。P-Median の固定費0は、このモードで固定費を目的関数に含めないことを示します。

## 3. 計算例2　二段階の拠点配置

[二段階の入力 JSON](../tests/fixtures/two_echelon_scenario.json) を開きます。候補工場・DC は各3拠点、顧客需要は `a=7`、`b=3` です。工場・DC の開閉と両区間の出荷量を同時に決めます。顧客は複数 DC から需要を満たせます。

| 入力項目 | 設定内容 |
| --- | --- |
| `factories` | 工場の ID、生産容量、固定費 |
| `distribution_centers` | DC の ID、固定費、任意の容量。容量省略時は総需要を上限に使用 |
| `customers` | 顧客 ID と需要 |
| `inbound_unit_cost` | 工場 × DC の全区間の単位輸送費 |
| `outbound_unit_cost` | DC × 顧客の全区間の単位輸送費 |

```bash
python -m src.FacLoca.scm_solver_examples network tests/fixtures/two_echelon_scenario.json > "$scm_output/facility-network-result.json"
code --reuse-window "$scm_output/facility-network-result.json"
```

| 種別 | 開設 | 閉鎖 |
| --- | --- | --- |
| 工場 | `f1`、`f2` | `f3` |
| DC | `dc1`、`dc2` | `dc3` |

- `status` は `OPTIMAL`、`total_cost` は **51** です。内訳は工場固定費22、DC 固定費7、入荷輸送費10、出荷輸送費12です。
- `inbound` では `f1 → dc1` が6、`f2 → dc2` が4です。
- `outbound` では `dc1 → a` が6、`dc2 → a` が1、`dc2 → b` が3です。DC ごとに入荷と出荷が一致し、顧客 a は7、顧客 b は3を受け取ります。

Excel 資料にある総費用 **2,193,900** は別シナリオの値です。元の工場・DC 固定費、容量、輸送費の表が未提供のため、この値の再現は未確認です。

## 4. 自分の条件で再計算する

サンプルをコピーして編集します。固定費と輸送費は同じ通貨単位にそろえ、拠点を追加・削除する場合は対応する費用表の行・列も更新します。単段階の需要、容量、費用には整数を指定します。

```bash
cp tests/fixtures/facility_scenario.json "$scm_output/my-facilities.json"
cp tests/fixtures/two_echelon_scenario.json "$scm_output/my-network.json"
code --reuse-window "$scm_output/my-facilities.json" "$scm_output/my-network.json"
```

編集して保存後、再実行します。開設数を固定して比較する場合は、最初のコマンドで `--mode p-median` を指定します。

```bash
python -m src.FacLoca.facility_location "$scm_output/my-facilities.json" --mode capacitated > "$scm_output/my-facilities-result.json"
python -m src.FacLoca.scm_solver_examples network "$scm_output/my-network.json" > "$scm_output/my-network-result.json"
code --reuse-window "$scm_output/my-facilities-result.json" "$scm_output/my-network-result.json"
```

`OPTIMAL` は最適性が証明された解、`FEASIBLE` は実行可能で最適性が未証明の解です。`INFEASIBLE` の場合は、需要を供給容量内で満たせるか確認してください。単段階モデルでは一つの顧客需要を複数拠点に分割できません。探索上限は既定で10秒で、必要に応じて `--time-limit 60` のように指定できます。

### 基準案と統廃合案を比較する

合成データの基準案と、西拠点を候補から外した東拠点への集約案を比較します。各案の顧客 ID と需要は一致させ、費用を同じ単位にそろえます。

```bash
python -m src.FacLoca.compare_scenarios tests/fixtures/facility_scenario.json tests/fixtures/facility_consolidation.json
```

`cost_change` は **代替案 − 基準案** です。基準案は総費用20、集約案は32で、差は **+12**（輸送費 +16、固定費 −4）です。顧客 A の需要4が西から東に移ります。両案の最適性を確認した場合は `both_optimal: true`、どちらかに解が得られなかった場合は `comparison: null` になります。

### QGIS で需要配分を確認する

各候補拠点・顧客に WGS 84 の経度 `lon` と緯度 `lat` を設定します。合成シナリオには座標が含まれています。既存の親フォルダー内に、新しい出力先を指定します。

```bash
python -m src.FacLoca.export_allocations tests/fixtures/facility_scenario.json "$scm_output/baseline-gis"
python -m src.FacLoca.export_allocations tests/fixtures/facility_consolidation.json "$scm_output/consolidation-gis"
```

QGIS で `facilities.geojson`（候補と開設状態）、`customers.geojson`（顧客と割当先）、`allocations.geojson`（配分先との直線）をベクターレイヤーとして読み込みます。直線は需要配分の関係を示します。拠点と顧客が同じ座標の場合は顧客レイヤーで割当先を確認できます。

### 拠点配置から配送計画に渡す

単段階モデルの割り当てを、既存の VRPTW ソルバーが読める拠点別シナリオに変換します。[配送用の合成データ](../tests/fixtures/facility_routing.json)には、顧客の時間窓・作業時間、拠点ごとの車両、全地点の順序と有向距離・時間行列が含まれます。外部 API や DB 接続は不要です。

```bash
python -m src.FacLoca.to_delivery tests/fixtures/facility_scenario.json tests/fixtures/facility_routing.json "$scm_output/delivery-inputs"
python -m src.delivery.delivery_plan solve "$scm_output/delivery-inputs/depot-1.json" "$scm_output/west-plan"
python -m src.delivery.delivery_plan solve "$scm_output/delivery-inputs/depot-2.json" "$scm_output/east-plan"
```

`manifest.json` に拠点 ID と入力ファイルの対応が載ります。基準案では `depot-1.json` が西（顧客 A）、`depot-2.json` が東（顧客 B）です。各計画の `report.html` を開くと、積載量がそれぞれ4/5と3/7で、顧客の時間窓を満たすことを確認できます。合計は7.0 km、走行14分です。集約案では東だけの入力が生成され、両顧客を1台で配送します。

## 5. テストを実行する

```bash
PYTHONPATH=src python -m unittest discover -s tests -p 'test_facility_location.py' -v
PYTHONPATH=src python -m unittest discover -s tests -p 'test_scm_solver_examples.py' -v
```

単段階4件、二段階と利益最大化の参照例で3件が合格します。必要な結果ファイルは一時フォルダーから保存先へコピーしてください。実業務データは Git 管理外に保存します。

### 参考　Excel 資料の利益最大化 LP

```bash
python -m src.FacLoca.scm_solver_examples shipment
```

`status` は `OPTIMAL`、出荷量は店舗 A が30、店舗 B が20、最大利益は 7,200 です。浮動小数点の丸めにより、出荷量は 30 や 20 に近い小数として表示される場合があります。
