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

### From delivery routes to facility and shipment decisions

This development preview of SCM Console covers three decisions. Where should facilities open? How much should each plant and distribution center (DC) ship? Which vehicles can serve the stops on time? The three demos use independent synthetic inputs. Their costs cannot be added together.

### Development milestones · December 2026

| Dates | Design and implementation |
| --- | --- |
| Dec 6 | Verified PostgreSQL/PostGIS inputs and capacity-constrained vehicle routing (CVRP). Added service start windows to the routing problem (VRPTW). |
| Dec 6–9 | Separated arrival, waiting, service start and completion in maps, schedules and Gantt charts. Tested persistence in an isolated database and checked routes in QGIS. Released v0.2.0 on Dec 9. |
| Dec 9–10 | Added facility opening, customer assignment, consolidation comparisons and two-echelon shipment planning. A CLI handoff prepares delivery inputs by facility. |
| Dec 11 | Extended routing to multiple depots, vehicle-specific capacities, shifts, rates, eligibility and paired pickups and deliveries. Compared driving time and vehicle cost. |
| Dec 11–12 | Built directed road matrices with turn restrictions, excluded unreachable legs and retained route geometry for display. |
| Dec 13–15 | Brought the three models into the bilingual web preview. Added vehicle, depot and stop creation, location editing, shipment controls and recalculation. STEP 6 is a v1.0.0 preview. |

Python calls three Google OR-Tools solvers. CP-SAT chooses open facilities and assigns each customer to one site. SCIP minimizes opening and transport costs using binary opening decisions and continuous flows. It enforces capacity, balanced DC flows, exact demand and optional fixed shipment quantities. RoutingModel chooses vehicles, visit order and service times under capacity, time and road constraints. The [CLI handoff](facility-location-guide.en.md) connects single-stage assignments to delivery inputs. The web tabs run independently.

### Three demonstrations

After [setup](../README.en.md), run `python -m src.web` from the repository root. Allow about 20 seconds for startup. The diagrams work without a database or map API key.

#### 1. [Facility location](http://127.0.0.1:8765/#facility-en) — Can two sites handle demand?

With five candidates and twelve customers, set P-Median to two sites. West receives 20 units and East 22, exceeding capacities of 15 and 16. Transport costs 567. Even the two largest sites provide only 40 units of capacity against demand of 42. Switch to the capacitated model. West handles 14, North 12 and East 16. Transport costs 507 and fixed costs 380, totaling **887**. Both models have proven optima, but only the second includes fixed costs.

![Figure 1. The capacitated solution uses all 16 units of capacity at East.](images/scm-demo/facility-en.png)

*Figure 1. The capacitated solution uses all 16 units of capacity at East.*

#### 2. [Two-echelon](http://127.0.0.1:8765/#network-en) — Why can lower demand cost more?

Start with demands of 7 and 3. Reduce customer a to 6 and recalculate with blank shipment fields. Next, keep demand unchanged and fix f1 at 4 and dc1 at 3. A blank lets the solver choose, while zero stops shipments. The table shows proven optima in example cost units.

![Figure 2. The third run fixes f1 at 4 and dc1 at 3 with demand of 6 at customer a.](images/scm-demo/inputs-en.png)

*Figure 2. The third run fixes f1 at 4 and dc1 at 3 with demand of 6 at customer a.*

| Two-echelon run | Demand | Fixed | Plant to DC | DC to customer | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial | 10 | 29 | 10 | 12 | **51** |
| Demand change only | 9 | 29 | 9 | 9 | **47** |
| Same demand with fixed shipments | 9 | 29 | 17 | 15 | **61** |

Lower demand saved 4. Fixed shipments then added 14 at the same demand. One unit now travels from f1 to dc2 at a rate of 9, compared with 1 from f1 to dc1. Each DC sends three units to customer a. Lowering f1 capacity to 2 while fixing shipments at 4 produces a warning and keeps the previous result visible.

![Figure 3. The diagonal arrow shows one unit shipped from f1 to dc2. Total cost is 61.](images/scm-demo/network-en.png)

*Figure 3. The diagonal arrow shows one unit shipped from f1 to dc2. Total cost is 61.*

#### 3. [Delivery plan](http://127.0.0.1:8765/#en) — Does equal driving time mean equal cost?

Compare both objectives for twelve stops, demand of 24 and four available vehicles. Two vehicles operated in both runs. Driving time excludes waiting and service. Inspect the schedule to check the full working day.

![Figure 4. Vehicle 03 serves five stops in purple and Vehicle 04 serves seven in orange.](images/scm-demo/delivery-en.png)

*Figure 4. Vehicle 03 serves five stops in purple and Vehicle 04 serves seven in orange.*

| Delivery run | Distance | Vehicle 03 | Vehicle 04 | Total driving | Cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Driving time | 28.6 km | 56 min | 66 min | 122 min | JPY 16,220 |
| Vehicle cost | 30.8 km | 48 min | 74 min | 122 min | JPY 16,100 |

Moving eight driving minutes from a vehicle costing JPY 55 per minute to one costing JPY 40 saved **JPY 120** with the same fixed charges. Distance rose by 2.2 km. These are feasible solutions from a time-limited search. Optimality is unproven and reruns may differ.

![Figure 5. Both plans take 122 driving minutes, with different distances and vehicle costs.](images/scm-demo/comparison-en.png)

*Figure 5. Both plans take 122 driving minutes, with different distances and vehicle costs.*

### Evidence and limits

An Osaka pilot changed a two-edge route to 40 edges after turn restrictions were applied. The latest recorded import covered 25 of 40 restrictions. Local parking feasibility remains unverified. [Development log](development-log.en.md) · [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)

The test run for this revision passed 72 of 73 tests. One required a disposable PostgreSQL database and was skipped. Chrome checks covered edits, recalculation and retention of previous results after conflicts. Google map selection and address search used mocks. The demo road grid is synthetic. Address text alone does not move a routing point. Operational use requires validated roads, costs, hours and vehicle schedules. Automatic cross-tab planning, database administration and AI integration remain future work.

[日本語に戻る](#日本語) ・ [Roadmap](../ROADMAP.en.md) ・ [Design and tests](design.en.md)

---

**資料の基準 / Reference revision**　`develop` · [548a4cf](https://github.com/lanhu1971/UbuntuHome/commit/548a4cf) · 2026-12-15

[ロードマップ](../ROADMAP.md) ・ [設計・テスト仕様](design.md) ・ [開発ログ](development-log.md) ・ [単段階デモ](../src/web/facilities.py) ・ [二段階入力](../tests/fixtures/two_echelon_scenario.json) ・ [配送デモ](../src/web/__main__.py)
