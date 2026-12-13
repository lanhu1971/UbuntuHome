# 設計・数理モデル・テスト仕様

日本語 · [English](design.en.md)

現行 v0.1.0 の[システム構成](../README.md#システム構成)、[DB 定義と ER 図](../README.md#実dbの定義)、[CVRP・VRPTW の数理モデル](../README.md#cvrpvrptw-の数理モデル)、[実行・テスト手順](../README.md#テスト方法)は README に記載しています。以下は v0.2.0 の実装方針とテスト仕様です。

## STEP 6 · 統合 Web 画面のプレビュー（v1.0.0）

ループバック限定のサーバーで `/` に画面を表示します。起動時に同一の VRPTW 入力を既存の走行時間・車両費用の目的関数で各1回解き、両実行可能解を同一の車両単価で集計します。KPI は全車両の合計で、顧客訪問または正の走行距離がある車両を稼働台数に数えます。車両選択では経路図と時刻表を絞り込みます。検証項目は目的関数切替、選択案の JSON 保存、モバイル幅、入力名のエスケープです。DB 書き込みや外部通信は行いません。

拠点配置タブは後述の単段階 CP-SAT モデルを起動時に独立して解きます。合成例は格子上の縦横1区間・需要1あたり輸送単価3、総需要42です。容量制約付きの最適解は西・北・東を開設し輸送費507、固定費380です。P-Median の開設数2では輸送費のみ567です。費用範囲が異なるため差額を削減額として扱いません。図の直線は担当関係を表し、拠点を絞っても KPI は全体の値です。実行不可能・解未確認の場合は配分を描画しません。

## 経路結果と可視化

- 計画ごとに入力の種類、解の状態、コストの単位を記録します。車両ごとに訪問順、需要合計、容量、区間距離・時間を保持します。車両名や顧客名の重複に備え、結果の関連付けには識別子を使います。
- VRPTW の Time 次元は作業開始時刻として扱います。前地点の作業終了時刻と辺走行時間から到着を算出し、作業開始と到着の差を待機とします。出力用の解では OR-Tools の finalizer で訪問時刻を確定します。表示上の待機は次の訪問地点に割り当てます。
- 現行の行列 API は区間の距離と時間を提供します。STEP 2 は独立した行列と WGS 84 の地点を入力に取り、地図に直線の略図であることを表示します。道路形状を追加取得する場合は費用、利用条件、保存可否を確認します。
- 距離は m、入力走行時間は秒、ソルバーの走行時間と時刻は分で保持します。積載率は車両の需要合計を容量で割り、ゼロ容量は表でダッシュ表示します。

## DB と QGIS

- `delivery_plans` に計画 ID、作成時刻、バージョン付き JSONB の計画を保存します。車両別経路と順序付き停車は同じ文書に含めます。入力行列を保存対象から外し、距離・時刻・訪問順を再出力に必要な結果として保持します。
- 計画全体を一つのトランザクションで保存し、途中失敗時はロールバックします。保存を通常のソルバー実行から明示的に選択できるようにします。
- QGIS 連携には WGS 84 の GeoJSON を使います。地点には車両 ID と訪問順、経路区間には車両 ID、区間両端の訪問順、経路の種類を付けます。QGIS 3.34.4 の OGR プロバイダーでレイヤーの読み込み、属性、描画、プロジェクトの保存・再読込を確認済みです。他バージョンは未確認です。

## テスト仕様

| 対象 | 確認条件 |
| --- | --- |
| v0.1.0 回帰 | PostGIS CVRP の解、API 確認での中止、モック行列、合成データでの VRPTW と解なし分岐を確認 |
| 時刻と容量 | 時間窓を満たし、到着から開始までの待機と作業長が一致。容量上限と積載率の境界値を確認 |
| 可視化 | 地図・車両別時刻表・ガントチャートで同じ車両と訪問順を表示。直線と道路形状を識別できる |
| DB 保存 | 使い捨て DB にマイグレーションを適用し、保存・読込で件数、順序、集計が一致。失敗と再実行を確認 |
| QGIS | 座標系・地物件数・属性を確認し、地点と経路を重ねて表示 |
| 外部 API | 通常のテストは合成データとモックを使用。実呼び出しが承認された場合のみ、要素数を確認して実施 |

## 拠点配置モデル（v0.3.0）

候補拠点を $j$、顧客を $i$ とします。拠点の開設を $y_j$、顧客の割り当てを $x_{ij}$ で表し、どちらも二値変数です。需要は $q_i$、単位需要あたりの輸送費は $c_{ij}$、拠点固定費は $f_j$、容量は $Q_j$ です。

### 単段階の定式化

顧客集合を $I$、候補拠点集合を $J$ とします。共通の割り当て制約は次のとおりです。

```math
\begin{aligned}
\sum_{j\in J} x_{ij} &= 1 && \forall i\in I,\\
x_{ij} &\le y_j && \forall i\in I,\ j\in J,\\
x_{ij},y_j &\in \{0,1\} && \forall i\in I,\ j\in J.
\end{aligned}
```

P-Median は開設数を $p$ に固定し、需要で重み付けした輸送費を最小化します。このモードでは容量と開設固定費は使いません。

```math
\min \sum_{i\in I}\sum_{j\in J} q_i c_{ij}x_{ij}
```

```math
\text{s.t.}\quad \sum_{j\in J}y_j=p.
```

容量制約付きモデルは開設数を決定し、容量制約のもとで輸送費と開設固定費の合計を最小化します。

```math
\min \left(
\sum_{i\in I}\sum_{j\in J} q_i c_{ij}x_{ij}+\sum_{j\in J} f_j y_j
\right)
```

```math
\text{s.t.}\quad \sum_{i\in I}q_i x_{ij}\le Q_jy_j \quad \forall j\in J.
```

これらの式は [CP-SAT 実装](../src/FacLoca/facility_location.py) に対応します。

入力には一意の文字列 ID、正の整数需要、全顧客と全候補の非負整数輸送費を指定します。固定費と需要に比例した輸送費は同じ通貨単位にそろえます。既定の探索上限は 10 秒です。JSON の `OPTIMAL` は最適性が証明された解、`FEASIBLE` は最適性未証明の実行可能解です。`INFEASIBLE` や `UNKNOWN` は割り当てを出力しません。

## 二段階拠点配置モデル

工場 $i$ と DC $j$ の開設を二値変数 $u_i,v_j$、工場から DC への量を $x_{ij}$、DC から顧客 $k$ への量を $z_{jk}$ とします。出荷量は非負の連続変数です。目的は工場固定費、DC 固定費、入荷輸送費、出荷輸送費の合計最小化です。

工場集合を $I$、DC 集合を $J$、顧客集合を $K$ とします。

| 記号 | 意味 |
| --- | --- |
| $F_i,G_j$ | 工場・DC の開設固定費 |
| $a_{ij},b_{jk}$ | 工場から DC、DC から顧客までの単位数量あたり輸送費 |
| $A_i,C_j$ | 工場の生産容量、DC の取扱容量 |
| $d_k,D$ | 顧客需要と総需要 |

### 目的関数

```math
\begin{aligned}
\min & \Bigl( \sum_{i\in I} F_i u_i + \sum_{j\in J} G_j v_j\\
&{}+ \sum_{i\in I}\sum_{j\in J} a_{ij}x_{ij} + \sum_{j\in J}\sum_{k\in K} b_{jk}z_{jk} \Bigr)
\end{aligned}
```

### 制約条件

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

制約式は順に、工場容量、顧客需要の充足、DC の入出荷一致、DC 容量と開閉の連動を表します。 $B_j$ は有効な DC 容量です。全顧客の需要をちょうど満たすため、各 DC の出荷は総需要 $D$ を超えません。容量が指定された場合は小さい方を使い、未指定の場合は $D$ を使います。顧客需要は複数の DC から分割して満たせます。

実装では工場から DC への出荷量に $x_{ij}\le\min(A_i,B_j)$、DC から顧客への出荷量に $z_{jk}\le\min(B_j,d_k)$ という上限を設定します。これは上記制約から導かれる上限です。開閉は二値、出荷量は連続のため、このモデルは混合整数線形計画（MILP）です。[OR-Tools SCIP 実装](../src/FacLoca/scm_solver_examples.py)

入力 JSON は `factories`（`id`、`capacity`、`fixed_cost`）、`distribution_centers`（`id`、任意の `capacity`、`fixed_cost`）、`customers`（`id`、`demand`）、全区間の `inbound_unit_cost` と `outbound_unit_cost` です。結果は工場と DC の開設・閉鎖一覧、各区間の出荷量と費用内訳を出力します。Excel 例の C34 が費用合計、C35～C38 が四つの費用、D19:D24 と D28:D30 が開閉、J19:L24 と J28:L30 が出荷量に対応します。

### 合成シナリオの検算

| モデル | 最適解の検算 |
| --- | --- |
| P-Median | 東拠点のみを開設し、輸送費は $4\times5+3\times2=26$ |
| 容量制約付き単段階 | 西に需要4、東に需要3。輸送費 $4\times1+3\times2=10$、開設固定費 $4+6=10$、合計20 |
| 二段階 | 工場 `f1`・`f2` と DC `dc1`・`dc2` を開設。四つの費用項目は順に22、7、10、12で、合計51 |

いずれも合成シナリオの `OPTIMAL` を確認済みです。Excel 資料の二段階モデルで提示された 2,193,900 は、元の費用・容量表が未提供のため再現未確認です。[実行・結果確認の手順](facility-location-guide.md)

## 複数デポ VRPTW（v0.4.0）

車両ごとに出発デポと帰着デポを固定し、容量は車両別に指定します。顧客の訪問時刻に加え、経路の出発と帰着も各デポの時間窓を満たします。入力の `depot_ids` は需要・作業時間がゼロの地点を指定し、全デポがいずれかの車両の端点として使われる必要があります。出発と帰着が異なる車両は、顧客の割り当てがなくてもデポ間を移動し、その走行時間を計上します。`depot_ids` を省略すると従来のデポ ID 1・08:00～17:00 の単一デポ方式で計算します。

車両 $k$ の稼働時間を $[s_k,e_k]$ とすると、出発時刻と帰着時刻はこの区間と各端点のデポ時間窓の共通部分に属します。顧客 $i$ に担当可能車両集合 $V_i$ を指定した場合、訪問車両は $V_i$ に属します。どちらも指定しない場合は既存のデポ時間窓と容量で計算します。

`objective: vehicle_cost` の目的関数は、各車両の固定費（顧客を1件以上担当する場合のみ）と、走行時間（各区間を分に切り上げ）の合計に車両別単価を掛けた走行費の総和です。顧客を担当しないデポ間回送には走行費のみ計上し、待機と作業には走行費を掛けません。目的を省略した場合は従来どおり走行時間を最小化します。

`pickup_deliveries` を指定すると、ペアの集荷と配送を同じ車両に割り当て、訪問順で集荷を先にします。時刻が同じでも順序は維持します。ペアの数量を集荷で加算し、配送で減算します。通常の配送分は出発時に積み、帰着時の積載量はゼロです。各地点で積載量は0以上かつ車両容量以下となります。計画の車両別 `load` は最大積載量を、地点別 `load_after` は作業後の積載量を示します。

配送計画比較では、同じ入力の目的関数だけを変更します。両案の車両費用を同一の固定費・走行単価で再計算し、差分は「費用重視案 − 時間重視案」とします。出力は探索で得られた実行可能解の比較です。

## 有向道路ネットワーク（v0.5.0）

辺を `from`、`to`、`distance_m`、`duration_s` で指定します。反対方向の移動を許す場合は逆向きの辺も入力します。`forbidden_turns` の各項目は通行を禁止する「進入元・交差点・退出先」の3地点です。`ban_u_turns` は来た地点に直ちに戻る遷移を禁止します。

最短路探索では、現在地点と進入元を一つの状態として扱い、走行時間を最小化します。同じ時間の経路では距離が短い方を採用し、両方の値を同一経路から集計します。各出発地・目的地を独立に計算するため、配送地点を挟んだ進入方向の情報は行列に引き継がれません。到達不能の区間がある場合、CLI は行列を出力して終了コード1を返します。

配送計画の `--road-network` は、シナリオの `nodes` 順に `road_node_id` を読み、距離と時間の行列を生成して解に渡します。到達不能な区間は候補から除外して解きます。拠点間に経路がなくても、各車両が担当顧客を訪問して指定拠点へ帰着できれば計画を作成します。道路入力に `coordinates`（道路ノード ID → WGS 84 の `[経度, 緯度]`）を指定した場合は、距離・時間を算出した経路の座標列を計画に保持します。HTML と GeoJSON はその座標列を表示し、GeoJSON の `geometry_source` は `road_network` です。座標がない道路入力は引き続き訪問地点間の直線を使います。

### OSM 道路データの取込仕様

[取込処理](../src/road_network/osm_pilot.py) は小範囲のローカル [OSM XML](https://wiki.openstreetmap.org/wiki/OSM_XML) を読みます。以下は本システムが扱う [OSM 要素](https://wiki.openstreetmap.org/wiki/Elements) の範囲です。

| 入力 | 道路網 JSON への変換 |
| --- | --- |
| `node` | `id` は文字列。辺に使う地点の `lon`, `lat` を `coordinates[id]` に WGS 84 の [経度, 緯度]（度）で格納します。 |
| `way` | `nd ref` の隣接ペアごとに辺を作ります。同一 ID のペアや座標が欠けるペアは飛ばし、欠落区間をつなぎません。交差して見えても共有ノードがなければ接続しません。同じ有向ノード対は1辺にまとめます。 |
| `highway` | 対象は `motorway`, `trunk`, `primary`, `secondary`, `tertiary`, `unclassified`, `residential`, `service`, `living_street`, `motorway_link`, `trunk_link`, `primary_link`, `secondary_link`, `tertiary_link`。 |
| 通行条件 | `motorcar → motor_vehicle → vehicle → access` の順で最初に存在する値を採用し、未指定は `yes`。対象は `yes`, `designated`, `permissive` のみです。 |
| [`oneway`](https://wiki.openstreetmap.org/wiki/Key:oneway) | `yes/1/true` は記載順、`-1` は逆順、`no/0/false` は双方向。省略時は `junction=roundabout` または `highway=motorway` なら記載順、それ以外は双方向です。未知の値は道路を除外し `unsupported_oneway_ways` に数えます。 |
| 辺の重み | 半径 6,371,000 m の球面上でハーサイン式により距離 d（m）を求め、`distance_m = max(1, round(d))`、`duration_s = max(1, round(distance_m * 0.12))`。辺ごとに Python の丸めを適用します。一律 30 km/h の仮定で、信号待ちや実速度は含みません。 |

`python -m src.road_network.osm_pilot area.osm A S > network.json` は指定順に道路ノード ID を `stop_nodes` に設定し、帰属表示を `attribution` に出力します。規制に関係する道路とノードも含めて抽出してください。`import_stats` の `imported_restrictions` と `skipped_restrictions` はリレーション件数です。理由別の `skipped_restriction_reasons` も確認してください。見送った規制は探索に反映されません。

### 左側駐車のための到着方向判定

[道路行列の計算](../src/road_network/matrix.py) が判定するのは**到着時に配送先が車両の左側にあるか**です。[OSM の路上駐車情報](https://wiki.openstreetmap.org/wiki/Street_parking)（`parking:left` 等）は取り込みません。駐停車の可否、車両の収容余地、横断の必要性は別途確認します。

道路脇の配送先 P を `left_side_stops[S]` に指定します。S は手動で対応づけた道路ノード、A は進入元です。A と S は `coordinates` から読み、全点で x は経度、y は緯度です。候補の座標が欠ける場合は入力エラーです。

![A から S へ進むと配送先 P が左側にある道路図](left-side-arrival.svg)

**A** 進入元　**S** 道路上の停車地点　**P** 配送先

A から S に向かうとき、図の P は進行方向の左側です。最終辺 A→S と S→P の外積 C（平方度）で左右を判定します。

```math
C=(x_S-x_A)(y_P-y_S)-(y_S-y_A)(x_P-x_S)
```

| 判定条件 | 位置 | 左側到着の判定 |
| --- | --- | --- |
| `C > 10⁻¹⁵` | 左側 | 到着許可 |
| `C < 0` | 右側 | 到着禁止 |
| `0 ≤ C ≤ 10⁻¹⁵` | 直線上または閾値以内 | 到着禁止 |

1. S に入る有向辺 A→S を列挙し、`stop_approaches[S]` があればその進入元に限定します。
2. 上表で到着許可となる進入辺だけを残します。局所平面での左右判定で、道路からの距離や車線幅は評価しません。
3. 不許可方向からの通過は認め、許可方向からの到着まで探索します。該当経路がなければ距離・時間は `null`、`unreachable_pairs` に起終点の添字（0始まり）を記録します。制約は顧客単位ではなく道路ノード単位で、同一ノード間は進入判定なしで0です。

### U ターン禁止と転向規制

- **即時反転禁止** — `ban_u_turns=true` の場合、A→B→A を禁止します。
- **交差点別禁止** — OSM の `no_u_turn` が指定する交差点で、該当する進入辺から退出辺への移動を禁止します。
- **複数道路経由の禁止** — `forbidden_sequences` に登録した連続ノード列全体を通る経路を除外します。

[OSM の転向規制](https://wiki.openstreetmap.org/wiki/Relation:restriction) は `type=restriction` の `from`（進入道路）、`via`（経由点または経由道路列）、`to`（退出道路）から変換します。進入・退出は各1道路で、有向経路が一意に決まる場合に限ります。`except` や `restriction:*` 付き、未対応の構成、候補なし、複数候補は見送ります。

| 条件 | 遷移 A→B→D の判定 |
| --- | --- |
| `ban_u_turns=true` | 全道路で D=A なら禁止します。既定は `false`。角度で判定しないため、別ノードに戻る折り返しはこの条件だけでは禁止できません。 |
| `via` がノード B | 進入辺 A→B と退出辺 B→D を組み合わせます。`no_u_turn` で同じ道路なら D=A の候補だけを残し、別道路なら D≠A でも対象です。確定した禁止遷移を `forbidden_turns` に格納します。 |
| `via` が道路列 | 記載順に各道路を端から端まで通行可能な向きでつなぎます。各経由道路内のノード重複は対象外です。`no_*` では進入から退出までの4点以上の列を `forbidden_sequences` に格納し、列全体が一致した場合だけ禁止します。 |
| `only_*` | 進入以降の各分岐で同じ経路履歴に許された次ノードを合算し、それ以外を禁止します。禁止列が3点なら `forbidden_turns`、4点以上なら `forbidden_sequences` に変換します。 |

探索は直前の辺に加え、禁止列の先頭と一致する最長の末尾履歴を保持します。次ノード追加時に即時反転禁止、禁止3点、禁止列のいずれかに該当すればその遷移を除外します。`ban_u_turns=false` でも個別規制は有効です。**配送区間ごとに履歴を初期化するため、配送先で停車して次の区間で引き返す動きは検出できません。**

### 計算例と受入条件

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

配送先は S の北側です。W→S は C ≈ +10⁻⁷、E→S は C ≈ −10⁻⁷ です。次の各行は上記入力から独立に変更した E→S の結果です。

| 変更 | 採用経路 | 距離・時間 |
| --- | --- | --- |
| `left_side_stops` を削除 | E→S | 90 m・11秒 |
| 変更なし | E→S→W→S（最初の S は通過） | 270 m・33秒 |
| `ban_u_turns=true` | S→W→S が禁止され到達不能 | `null`・`null` |
| `forbidden_turns=[["S","W","S"]]` を追加 | 個別禁止により到達不能 | `null`・`null` |

### 往復配送での道路制約の比較

```bash
python -m src.delivery.compare_plans tests/fixtures/road_side_scenario.json --road-network tests/fixtures/road_side_comparison.json
```

シナリオの目的関数、個別の転向禁止、手動の進入指定は固定します。道路網の即時反転禁止フラグを上書きし、必須の `left_side_stops` の適用有無と組み合わせます。各車両に `fixed_cost` と `cost_per_driving_minute` を指定してください。合成例では稼働車両の固定費100、走行1分あたり10とします。

| 条件 | 距離（m） | 走行時間（分） | 車両費用 |
| --- | ---: | ---: | ---: |
| `baseline` | 6000 | 12 | 220 |
| `left_only` | 8000 | 16 | 260 |
| `ban_only` | 6000 | 12 | 220 |
| `both` | 9000 | 18 | 280 |

即時反転禁止は区間内に適用され、配送先で履歴がリセットされます。表は実行可能解の比較です。解が得られないケースは `no_solution_found`、基準または比較対象の解がない場合は基準との差を `null` とします。

### 実道路データと経路エンジンの比較

| 候補 | 進入方向・道路制約 | 表示・保存・運用 |
| --- | --- | --- |
| Google Routes API | `sideOfRoad` は道路側の希望、`heading` は到着時の進行方向を指定します。同一地点での併用には制限があります。 | マネージド API。結果の地図表示・保存には契約とポリシーが適用されるため、現在の独立データ用の保存経路には接続しません。[地点修飾](https://developers.google.com/maps/documentation/routes/location_modifiers) · [Routes API ポリシー](https://developers.google.com/maps/documentation/routes/policies) |
| OpenStreetMap（OSM） | 道路網のデータ源。経路計算は別途行い、候補地点への進入方向や駐停車可否は現地データと照合します。 | ODbL の帰属表示と、派生データベースを配布する場合の条件を確認します。[OSM の著作権とライセンス](https://www.openstreetmap.org/copyright) |
| OSRM | HTTP API の `approaches=curb` で道路側からの進入、`bearings` で方向候補を指定できます。適用されるターン制約は抽出プロファイルに依存します。 | Table で距離・時間、Route で GeoJSON を取得できます。自前運用では OSM データの抽出・更新が必要です。[OSRM API 5.24](https://project-osrm.org/docs/v5.24.0/api/) · [OSRM プロファイル](https://project-osrm.org/docs/v26.4.0/profiles) |
| pgRouting | PostgreSQL の有向辺と制約表を使えます。到着方向まで厳密に管理する場合は、進入辺を含む状態へグラフを展開する方法も比較します。 | PostGIS の道路形状と結合して QGIS に表示できます。参照した3.8マニュアルでは `pgr_trsp` の該当シグネチャが Proposed で、最短性の注意事項もあるため、採用版と出力を確認します。[pgRouting 3.8 の TRSP](https://access.crunchydata.com/documentation/pgrouting/latest/pgr_trsp.html) |

v0.5.0 の次の検証では、小規模な道路データを用意し、一方通行・禁止ターン・到達不能・指定した進入方向の4項目を、合成テストと同じ期待値で比較します。距離と時間を出した経路と地図に描く経路が一致するかも確認します。OSM を利用する場合は抽出日、区域、プロファイル、帰属表示を記録します。各サービスへの実リクエスト、実道路での違法進入・駐停車の検出精度、処理性能は未検証です。
