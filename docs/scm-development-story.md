# SCM 最適化システムの開発経緯
## 配送ルートの計算から、拠点配置と出荷条件の比較へ

[日本語](#日本語) ・ [English](#english)　｜　2026年12月15日　｜　STEP 6 開発版・SCM Console

## 日本語

**配送先の需要が減ったのに、なぜ輸送費が増えたのか。** この問いを実際に条件を変えて確かめられるようにするまでが、今回の開発の歩みです。出発点は、荷物が車両に収まり、指定時間内に届けられる訪問順を求めることでした。そこから、配送を担当する拠点、工場からの出荷量、道路の通行条件まで、計画を左右する要素を順にモデルに加えました。

| デモで確かめた問い | 結果 | 判断のポイント |
| --- | --- | --- |
| 2拠点で12顧客を担当できるか | 輸送費を最小にする2拠点案は西・東とも容量超過 | 立地と同時に処理能力を確認する |
| 需要を10から9に減らすとどうなるか | 総費用は51から47へ。同じ需要9でも出荷量を指定すると61へ | 需要と出荷指定の影響を分ける |
| 総走行時間が同じなら車両費用も同じか | どちらも122分。費用重視案は120円安く、2.2 km長い | 車両別の単価と距離も確認する |

以下は合成データによる検証です。3画面にはそれぞれ異なる入力を使っています。拠点配置の費用は例題の費用単位、配送計画はデモの円単価です。画面間の金額は合算できません。

### 1. どのような課題から開発を進めたか

| 時期 | 開発段階 | 設計上の課題と実装 |
| --- | --- | --- |
| 12月6日 | STEP 1　配送計算の基盤 | PostgreSQL・PostGIS の地点情報と距離・時間行列を使い、車両容量を守る CVRP と、作業開始時間帯も守る VRPTW を検証。道路距離と走行時間を別の指標として扱った。 |
| 12月6〜9日 | STEP 2　計画の可視化 | 訪問順だけでは待ち時間の理由が分からないため、到着・作業開始・終了を分け、地図、時刻表、ガントチャートに表示。隔離した DB で保存と再出力を検証し、QGIS で地点と経路を照合した。 |
| 12月9〜10日 | STEP 3　拠点配置 | 配送の出発地を決める段階にさかのぼり、開設拠点と顧客の担当関係を計算。統廃合の比較、工場から物流センターを経由する出荷計画、担当顧客を配送計画へ渡す処理を追加した。 |
| 12月11日 | STEP 4　配車条件の拡張 | 出発・帰着拠点、車両ごとの容量・稼働時間・費用、担当制限、集荷と配送の順序を扱い、走行時間重視と車両費用重視を比較できるようにした。 |
| 12月11〜12日 | STEP 5　道路網 | 一方通行や曲がれない交差点を有向道路網に反映。到達不能な区間を配送計算から除き、計算に使った道路形状を表示に引き継いだ。 |
| 12月13〜15日 | STEP 6　Web 画面 | 3種類の計画を日英の SCM Console に集約。車両・拠点・配送先の追加、住所・位置の編集、出荷量と需要の変更、再計算までを画面から操作できるようにした。 |

12月9日に配送計画の可視化を含む `v0.2.0` をリリースしました。以後の STEP は開発段階を表し、統合画面は `v1.0.0` プレビューです。

### 2. 意思決定を三つのモデルに分けた理由

| モデル | 決定変数 | 最小化するもの | 守る条件 |
| --- | --- | --- | --- |
| 単段階の拠点配置 | 拠点を開くか、各顧客をどこに割り当てるか | 需要を加味した輸送費。容量制約付きでは開設固定費も加算 | 各顧客は開設した1拠点が担当。P-Median は開設数を固定し、容量制約付きモデルは各拠点の容量を守る |
| 二段階の拠点配置 | 工場・物流センター（DC）の開閉と各区間の出荷量 | 工場・DC の固定費と、工場→DC・DC→顧客の輸送費 | 工場・DC の容量、DC の入出荷一致、顧客需要の充足、任意の指定出荷量。複数 DC から1顧客へ出荷可能 |
| 配送計画 | 車両ごとの訪問先、順序、作業開始時刻 | 総走行時間、または稼働車両の固定費と走行時間に応じた費用 | 積載容量、時間窓、出発・帰着、担当車両、道路の通行条件 |

単段階では「誰が担当するか」、二段階では「どこから何単位送るか」、配送計画では「何時にどの車両で運ぶか」を決めます。たとえば、DC の取扱容量に余裕があっても、顧客の時間窓が狭ければ、割り当てた荷物を当日中に届けられるとは限りません。

```mermaid
flowchart TD
    A["候補拠点・需要・費用"] --> B["単段階配置 / CP-SAT"]
    B --> C["担当顧客と開設拠点"]
    C -. "CLI で拠点別に変換" .-> D["配送計画 / RoutingModel"]
    E["車両・時間窓・道路行列"] --> D
    F["工場・DC・顧客・区間単価"] --> G["二段階配置 / SCIP"]
    B --> H["SCM Console"]
    D --> H
    G --> H
```

Python から Google OR-Tools の各ソルバーを呼び出します。単段階の割り当てを拠点別の配送入力に変換する経路は [CLI の連携手順](facility-location-guide.md#拠点配置から配送計画に渡す) にあります。Web の3画面は独立しており、二段階の出荷変更は車両ルートに自動反映されません。

### 3. デモでたどる三つの判断

[セットアップ](../README.md) が済んだ環境で、リポジトリ直下から起動します。初期の配送2案の計算には約20秒かかります。以下の例はローカルの模式図で実演でき、DB 接続や地図 API キーは不要です。

```bash
python -m src.web
```

#### デモ A　西と東の2拠点だけで足りるか

[拠点配置を開く](http://127.0.0.1:8765/#facility-ja) → P-Median で開設数を2に設定 → 容量制約付きに切り替えます。候補は5か所、顧客は12件、総需要は42です。

![図1　容量制約付きの配置案。右側の配分需要を見ると、東拠点は容量16を使い切っています。](images/scm-demo/facility-ja.png)

*図1　容量制約付きの配置案。右側の配分需要を見ると、東拠点は容量16を使い切っています。*

| 計画 | 西 | 北 | 東 | 輸送費 | 開設固定費 |
| --- | ---: | ---: | ---: | ---: | ---: |
| P-Median・2拠点 | 20 | — | 22 | 567 | 対象外 |
| 容量制約付き | 14 | 12 | 16 | 507 | 380 |
| 各拠点の容量 | 15 | 14 | 16 | | |

P-Median の担当量を例題の容量と照合すると、西で5、東で6不足します。候補の中で容量が最も大きい2拠点を選んでも、合計は24＋16＝40です。総需要42を満たすには最低3拠点が必要です。容量制約付きでは北も開設し、3拠点で42を引き受けます。総費用は **507 ＋ 380 ＝ 887**。両案とも各モデルで最適性が証明されています。567は輸送費だけなので、887との差をそのまま追加費用とは解釈できません。

#### デモ B　需要が減っても費用が増える理由

[二段階拠点配置を開く](http://127.0.0.1:8765/#network-ja) → **出荷・需要の入力条件** を開き、次の順で再計算します。初期値に戻す場合は「初期条件に戻す」の後に「再計算」を押します。

![図2　3回目の計算条件。工場 f1 の出荷量は4、dc1 は3、顧客 a の需要は6です。](images/scm-demo/inputs-ja.png)

*図2　3回目の計算条件。工場 f1 の出荷量は4、dc1 は3、顧客 a の需要は6です。*

| 操作 | 総需要 | 固定費合計 | 工場→DC | DC→顧客 | 総費用 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 初期状態。顧客 a は7、b は3 | 10 | 29 | 10 | 12 | **51** |
| a の需要だけ6に変更。指定出荷量は全て空欄 | 9 | 29 | 9 | 9 | **47** |
| 需要9のまま、f1 の指定出荷量を4、dc1 を3に固定 | 9 | 29 | 17 | 15 | **61** |

3案とも最適性が証明されています。需要減少だけの影響は **−4**。同じ総需要9で出荷量を固定した影響は **＋14** です。固定費は変わらず、増えたのは両区間の輸送費です。

![図3　出荷指定後のフローと費用内訳。中央の斜めの矢印は f1 から dc2 への出荷1を示します。](images/scm-demo/network-ja.png)

*図3　出荷指定後のフローと費用内訳。中央の斜めの矢印は f1 から dc2 への出荷1を示します。*

**明細で確かめる点**　指定後は f1 が4を出荷し、dc1 は3しか受け取れません。そこで f1 から dc2 へ1を送ります。この区間の単価は9で、f1 から dc1 への単価1より高くなります。さらに顧客 a は dc1 と dc2 から各3を受け取ります。出荷量を指定する業務上の理由に、追加費用14を上回る価値があるかを検討できます。

指定欄の空欄は自動配分、0は出荷なしです。試しに f1 の上限を2に下げ、指定を4のまま再計算すると条件が矛盾します。画面は警告を出し、直前の結果を残します。

#### デモ C　同じ122分で費用が変わる理由

[配送計画を開く](http://127.0.0.1:8765/#ja) → 「走行時間重視」と「車両費用重視」を切り替えます。中央配送センター発着、配送先12件、総需要24、車両4台の初期計画です。

![図4　車両費用重視の経路。紫の車両03が5件、オレンジの車両04が7件を担当します。](images/scm-demo/delivery-ja.png)

*図4　車両費用重視の経路。紫の車両03が5件、オレンジの車両04が7件を担当します。*

| 計画 | 稼働台数 | 総距離 | 車両03 | 車両04 | 総走行時間 | 車両費用 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 走行時間重視 | 2 | 28.6 km | 56分 | 66分 | 122分 | 16,220円 |
| 車両費用重視 | 2 | 30.8 km | 48分 | 74分 | 122分 | 16,100円 |

車両03は毎分55円、車両04は毎分40円です。稼働車両と固定費が同じまま、単価が低い車両の走行が8分増え、高い車両が8分減っています。差額は **8分 × 15円 ＝ 120円**。一方で距離は2.2 km増えました。距離に比例する費用を別に負担する場合は、時間単価だけで選ぶ前にその影響も検討します。

![図5　計画比較。走行時間は同じ122分ですが、距離と車両費用が変わります。](images/scm-demo/comparison-ja.png)

*図5　計画比較。走行時間は同じ122分ですが、距離と車両費用が変わります。*

この表は制限時間内に得た**実行可能解の一例**です。最適性は未証明で、再計算時には別の経路や値になることがあります。総走行時間には待機や荷下ろしの時間を含めません。車両を選んで訪問表の到着・待機・作業開始・終了を確認してください。

### 4. 検証で分かったことと次の課題

- **道路の向きが計画を変える。** 大阪の小区域の試行では、転向規制を反映すると対象経路が2辺から40辺に変化しました。最新の開発ログで取り込めた規制は40件中25件です。現地の駐停車可否は未確認です。[検証記録](development-log.md) ・ [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
- **操作と計算を分けて検証した。** 数量・容量・費用の自動テストに加え、Chrome で入力変更、再計算、矛盾時の結果保持を確認しました。紹介対象の版では73件中72件成功、専用 PostgreSQL 環境を要する1件はスキップしました。Google マップの位置選択と住所検索はモックで確認しました。
- **実運用には追加の検証が必要。** デモの道路網は架空です。住所の文字列だけを変更しても計算地点は変わりません。実際に使う道路網、費用、営業時間を整備し、拠点別の配車まで成立するか確認する必要があります。Web での計画間の自動連携、DB 管理、AI 連携は今後の検討対象です。

**まとめ**　拠点を選ぶときは容量を、出荷量を決めるときは配分の自由度を、ルートを選ぶときは車両別の単価を確認します。条件を一つずつ変え、費用差を明細まで追えることが、今回のシステムで実演できるポイントです。

---

## English

### Development history of the SCM optimization system

**From calculating delivery routes to comparing facility locations and shipment conditions**

[日本語](#日本語) · [English](#english) · December 15, 2026 · STEP 6 development version of SCM Console

**Why did transport costs rise when demand at delivery destinations fell?** This is the story of how we developed a system that lets us investigate that question by changing the conditions ourselves. We began by finding a sequence of visits that would fit the loads into the vehicles and allow deliveries within the specified time windows. We then added, one by one, the factors that shape the plan, including which facilities serve which customers, how much each factory ships and which roads vehicles can use.

| Question explored in the demo | Result | What to consider |
| --- | --- | --- |
| Can 2 sites serve 12 customers? | The two-site plan that minimizes transport costs exceeds capacity at both West and East. | Check handling capacity when selecting locations. |
| What happens when demand drops from 10 to 9? | Total cost falls from 51 to 47. With the same demand of 9, fixing shipment quantities brings the cost to 61. | Separate the effect of demand from the effect of fixed shipment quantities. |
| Does equal total driving time mean equal vehicle costs? | Both plans take 122 minutes. The vehicle cost plan costs JPY 120 less and covers 2.2 km more. | Check each vehicle’s rate and the distance traveled. |

The following tests use synthetic data. Each of the three screens uses different inputs. Facility location costs use the cost units from the examples, while the delivery plan uses the demo’s rates in yen. The amounts shown on different screens cannot be added together.

### 1. What problems guided development?

| Dates | Development stage | Design challenges and implementation |
| --- | --- | --- |
| Dec 6 | STEP 1 · Foundations of delivery planning | Using location data from PostgreSQL and PostGIS and distance and time matrices, we tested the capacitated vehicle routing problem (CVRP) and the vehicle routing problem with time windows (VRPTW), which also constrains service start times. We treated road distance and driving time as separate measures. |
| Dec 6–9 | STEP 2 · Visualizing plans | Visit order alone did not explain why vehicles had to wait. We distinguished arrival, service start and service completion and displayed the plan on maps, schedules and Gantt charts. We tested saving and re-exporting plans in an isolated database and checked locations and routes in QGIS. |
| Dec 9–10 | STEP 3 · Facility location | We went back to the decision about where deliveries should start. We calculated which facilities to open and which customers each should serve. We added comparisons of consolidation options, shipment plans from factories through distribution centers and a way to pass assigned customers to delivery planning. |
| Dec 11 | STEP 4 · Extending vehicle assignment constraints | We included start and return depots, vehicle-specific capacities, operating hours and costs, eligibility restrictions and pickup-before-delivery precedence. We enabled comparison of plans optimized for driving time and vehicle cost. |
| Dec 11–12 | STEP 5 · Road networks | We represented one-way streets and prohibited turns at intersections in a directed road network. We excluded unreachable legs from routing and displayed the road geometry used in the calculations. |
| Dec 13–15 | STEP 6 · Web interface | We brought all three types of planning into the Japanese and English versions of SCM Console. Users can add vehicles, depots and stops, edit addresses and locations, change shipment quantities and demand, and recalculate plans from the interface. |

On December 9, we released `v0.2.0`, including delivery plan visualization. Subsequent steps represent stages of development. The integrated interface is a `v1.0.0` preview.

### 2. Why we divided decision-making into three models

| Model | Decision variables | What to minimize | Constraints |
| --- | --- | --- | --- |
| Single-echelon facility location | Whether to open each site and where to assign each customer | Demand-weighted transport costs. The capacitated model also includes fixed opening costs. | One open site serves each customer. P-Median fixes the number of open sites. The capacitated model enforces each site’s capacity. |
| Two-echelon facility location | Whether to open each factory and distribution center (DC), and how much to ship on each leg | Fixed factory and DC costs plus transport costs from factories to DCs and from DCs to customers | Factory and DC capacities, equal inbound and outbound quantities at each DC, fulfillment of customer demand and optional fixed shipment quantities. Multiple DCs can supply one customer. |
| Delivery planning | Stops, visit order and service start times for each vehicle | Total driving time, or fixed costs for active vehicles plus costs based on driving time | Load capacity, time windows, start and return depots, vehicle eligibility and road restrictions |

The single-echelon model determines who serves each customer. The two-echelon model determines how many units to ship and from where. Delivery planning determines which vehicle carries the goods and when. For example, even if a DC has spare handling capacity, narrow customer time windows may prevent all assigned goods from being delivered that day.

```mermaid
flowchart TD
    A["Candidate sites, demand and costs"] --> B["Single-echelon location / CP-SAT"]
    B --> C["Assigned customers and open sites"]
    C -. "Convert by site using the CLI" .-> D["Delivery planning / RoutingModel"]
    E["Vehicles, time windows and road matrices"] --> D
    F["Factories, DCs, customers and unit costs by leg"] --> G["Two-echelon location / SCIP"]
    B --> H["SCM Console"]
    D --> H
    G --> H
```

Python calls the Google OR-Tools solvers. The [CLI handoff instructions](facility-location-guide.en.md#hand-facility-allocations-to-delivery-planning) explain how to convert single-echelon assignments into delivery inputs for each site. The three web screens operate independently. Changing two-echelon shipments does not automatically update vehicle routes.

### 3. Three decisions illustrated by the demos

After completing [setup](../README.en.md), start the application from the repository root. Calculating the two initial delivery plans takes about 20 seconds. The following examples use local diagrams and require no database connection or map API key.

```bash
python -m src.web
```

#### Demo A · Are West and East enough on their own?

[Open Facility location](http://127.0.0.1:8765/#facility-en) → select P-Median and set the number of open sites to 2 → switch to the capacitated model. There are 5 candidate sites, 12 customers and 42 units of total demand.

![Figure 1. The capacitated location plan. The assigned demand on the right shows that East uses all 16 units of capacity.](images/scm-demo/facility-en.png)

*Figure 1. The capacitated location plan. The assigned demand on the right shows that East uses all 16 units of capacity.*

| Plan | West | North | East | Transport cost | Fixed opening cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| P-Median with 2 sites | 20 | — | 22 | 567 | Excluded |
| Capacitated | 14 | 12 | 16 | 507 | 380 |
| Capacity of each site | 15 | 14 | 16 | | |

Comparing the P-Median assignments with the example capacities reveals shortfalls of 5 units at West and 6 at East. Even the two largest candidate sites have a combined capacity of only 24 + 16 = 40. Meeting demand of 42 requires at least 3 sites. The capacitated model also opens North, and the three sites together handle all 42 units. The total cost is **507 + 380 = 887**. Both plans are proven optimal under their respective models. The figure of 567 covers transport alone, so the difference between 567 and 887 cannot be interpreted directly as an additional cost.

#### Demo B · Why costs can rise even when demand falls

[Open Two-echelon](http://127.0.0.1:8765/#network-en) → open **Shipment and demand inputs** and recalculate in the following order. To restore the initial values, select **Restore initial inputs** and then **Recalculate**.

![Figure 2. Inputs for the third run. Factory f1 ships 4 units, dc1 ships 3 and customer a requires 6.](images/scm-demo/inputs-en.png)

*Figure 2. Inputs for the third run. Factory f1 ships 4 units, dc1 ships 3 and customer a requires 6.*

| Action | Total demand | Total fixed costs | Factory → DC | DC → customer | Total cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Start with demand of 7 for customer a and 3 for b. | 10 | 29 | 10 | 12 | **51** |
| Change only a’s demand to 6. Leave all fixed shipment fields blank. | 9 | 29 | 9 | 9 | **47** |
| Keep demand at 9 and fix shipments at 4 for f1 and 3 for dc1. | 9 | 29 | 17 | 15 | **61** |

All three plans are proven optimal. Reducing demand alone changes total cost by **−4**. Fixing shipments at the same total demand of 9 changes it by **+14**. Fixed costs stay the same. Transport costs increase on both legs.

![Figure 3. Shipment flows and cost breakdown after fixing quantities. The diagonal arrow in the middle shows 1 unit shipped from f1 to dc2.](images/scm-demo/network-en.png)

*Figure 3. Shipment flows and cost breakdown after fixing quantities. The diagonal arrow in the middle shows 1 unit shipped from f1 to dc2.*

**What to check in the shipment details**

With the quantities fixed, f1 ships 4 units and dc1 can receive only 3. So f1 sends 1 unit to dc2. The unit cost on this leg is 9, higher than the unit cost of 1 from f1 to dc1. Customer a also receives 3 units each from dc1 and dc2. You can now consider whether the business reason for fixing shipment quantities justifies the additional cost of 14.

A blank field allows automatic allocation. A value of 0 means no shipments. Try reducing f1’s capacity to 2 while keeping its fixed shipment at 4 and recalculate. The conditions conflict, so the screen displays a warning and retains the previous result.

#### Demo C · Why costs differ for the same 122 minutes

[Open Delivery plan](http://127.0.0.1:8765/#en) → switch between **Driving time** and **Vehicle cost**. In the initial plan, vehicles start and finish at Central DC. There are 12 stops, 24 units of demand and 4 vehicles.

![Figure 4. Routes optimized for vehicle cost. Vehicle 03 in purple serves 5 stops, and Vehicle 04 in orange serves 7.](images/scm-demo/delivery-en.png)

*Figure 4. Routes optimized for vehicle cost. Vehicle 03 in purple serves 5 stops, and Vehicle 04 in orange serves 7.*

| Plan | Active vehicles | Total distance | Vehicle 03 | Vehicle 04 | Total driving time | Vehicle cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Driving time | 2 | 28.6 km | 56 min | 66 min | 122 min | JPY 16,220 |
| Vehicle cost | 2 | 30.8 km | 48 min | 74 min | 122 min | JPY 16,100 |

Vehicle 03 costs JPY 55 per minute and Vehicle 04 costs JPY 40 per minute. The active vehicles and fixed charges stay the same. The less expensive vehicle drives 8 minutes more, and the more expensive one drives 8 minutes less. The difference is **8 minutes × JPY 15 per minute = JPY 120**. Distance also increases by 2.2 km. If you pay additional costs based on distance, consider their impact before choosing a plan based on time rates alone.

![Figure 5. Plan comparison. Both plans take 122 driving minutes, but distance and vehicle costs differ.](images/scm-demo/comparison-en.png)

*Figure 5. Plan comparison. Both plans take 122 driving minutes, but distance and vehicle costs differ.*

The table shows **examples of feasible solutions** found within the time limit. Optimality is unproven, and recalculation may produce different routes or values. Total driving time excludes waiting and unloading. Select a vehicle and check arrival, waiting, service start and completion in the stop schedule.

### 4. What testing revealed and what remains to be done

- **Road direction changes the plan.** In a pilot covering a small area of Osaka, applying turn restrictions changed the route from 2 edges to 40. The latest development log records successful import of 25 of 40 restrictions. Whether stopping or parking is permitted at the actual locations remains unverified. [Test record](development-log.en.md) · [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
- **We tested user operations and calculations separately.** In addition to automated tests of quantities, capacities and costs, we used Chrome to verify input changes, recalculation and retention of previous results when conditions conflict. For the revision presented here, 72 of 73 tests passed. One test requiring a dedicated PostgreSQL environment was skipped. We used mocks to test location selection and address search on Google Maps.
- **Operational use requires further validation.** The demo road network is synthetic. Changing the address text alone does not move the routing point. We need to prepare the actual road network, costs and operating hours and verify that vehicle schedules are feasible at each site. Automatic integration between plans in the web interface, database administration and AI integration remain topics for future consideration.

**Summary**

Check capacity when choosing sites, flexibility in allocation when deciding shipment quantities and each vehicle’s rate when choosing routes. The system lets you change one condition at a time and trace cost differences down to the individual shipment or vehicle.

[Back to Japanese](#日本語) · [Roadmap](../ROADMAP.en.md) · [Design and tests](design.en.md) · [Development log](development-log.en.md) · [Single-echelon demo](../src/web/facilities.py) · [Two-echelon input](../tests/fixtures/two_echelon_scenario.json) · [Delivery demo](../src/web/__main__.py)

---

**資料の基準 / Reference revision**　`develop` · [548a4cf](https://github.com/lanhu1971/UbuntuHome/commit/548a4cf) · 2026-12-15

[ロードマップ](../ROADMAP.md) ・ [設計・テスト仕様](design.md) ・ [開発ログ](development-log.md) ・ [単段階デモ](../src/web/facilities.py) ・ [二段階入力](../tests/fixtures/two_echelon_scenario.json) ・ [配送デモ](../src/web/__main__.py)
