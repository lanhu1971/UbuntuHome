# 設計・数理モデル・テスト仕様

日本語 · [English](design.en.md)

現行 v0.1.0 の[システム構成](../README.md#システム構成)、[DB 定義と ER 図](../README.md#実dbの定義)、[CVRP・VRPTW の数理モデル](../README.md#cvrpvrptw-の数理モデル)、[実行・テスト手順](../README.md#テスト方法)は README に記載しています。以下は v0.2.0 の実装方針とテスト仕様です。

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

候補拠点を <i>j</i>、顧客を <i>i</i> とします。拠点の開設を <i>y</i><sub>j</sub>、顧客の割り当てを <i>x</i><sub>ij</sub> で表し、どちらも二値変数です。需要は <i>q</i><sub>i</sub>、単位需要あたりの輸送費は <i>c</i><sub>ij</sub>、拠点固定費は <i>f</i><sub>j</sub>、容量は <i>Q</i><sub>j</sub> です。

### 単段階の定式化

顧客集合を <i>I</i>、候補拠点集合を <i>J</i> とします。共通の割り当て制約は次のとおりです。

```math
\begin{aligned}
\sum_{j\in J} x_{ij} &= 1 && \forall i\in I,\\
x_{ij} &\le y_j && \forall i\in I,\ j\in J,\\
x_{ij},y_j &\in \{0,1\} && \forall i\in I,\ j\in J.
\end{aligned}
```

P-Median は開設数を <i>p</i> に固定し、需要で重み付けした輸送費を最小化します。このモードでは容量と開設固定費は使いません。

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

工場 <i>i</i> と DC <i>j</i> の開設を二値変数 <i>u</i><sub>i</sub>, <i>v</i><sub>j</sub>、工場から DC への量を <i>x</i><sub>ij</sub>、DC から顧客 <i>k</i> への量を <i>z</i><sub>jk</sub> とします。出荷量は非負の連続変数です。目的は工場固定費、DC 固定費、入荷輸送費、出荷輸送費の合計最小化です。

工場集合を <i>I</i>、DC 集合を <i>J</i>、顧客集合を <i>K</i> とします。

| 記号 | 意味 |
| --- | --- |
| <i>F</i><sub>i</sub>, <i>G</i><sub>j</sub> | 工場・DC の開設固定費 |
| <i>a</i><sub>ij</sub>, <i>b</i><sub>jk</sub> | 工場から DC、DC から顧客までの単位数量あたり輸送費 |
| <i>A</i><sub>i</sub>, <i>C</i><sub>j</sub> | 工場の生産容量、DC の取扱容量 |
| <i>d</i><sub>k</sub>, D | 顧客需要と総需要 |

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

最初の4つの制約は順に、工場の生産容量、顧客需要の充足、各 DC の入出荷量の一致、各 DC の開設状況に応じた出荷量の上限を表します。同じ顧客の需要を複数の DC で分担できます。

全顧客の需要を過不足なく満たすため、各 DC の出荷量は総需要 `D` を超えません。そこで、DC の有効容量 `B_j` には、指定容量 `C_j` と総需要 `D` の小さい方を使います。容量が未指定の場合は総需要 `D` を使います。

実装では、これらの制約から導かれる上限を区間ごとに設定します。

| 輸送区間 | 出荷量の上限 |
| --- | --- |
| 工場 → DC | `x_ij ≤ min(A_i, B_j)` |
| DC → 顧客 | `z_jk ≤ min(B_j, d_k)` |

工場と DC の開設は二値変数、出荷量は連続変数で表すため、このモデルは混合整数線形計画（MILP）です。[OR-Tools SCIP 実装](../src/FacLoca/scm_solver_examples.py)

入力 JSON は `factories`（`id`、`capacity`、`fixed_cost`）、`distribution_centers`（`id`、任意の `capacity`、`fixed_cost`）、`customers`（`id`、`demand`）、全区間の `inbound_unit_cost` と `outbound_unit_cost` です。結果は工場と DC の開設・閉鎖一覧、各区間の出荷量と費用内訳を出力します。Excel 例の C34 が費用合計、C35～C38 が四つの費用、D19:D24 と D28:D30 が開閉、J19:L24 と J28:L30 が出荷量に対応します。

### 合成シナリオの検算

| モデル | 最適解の検算 |
| --- | --- |
| P-Median | 東拠点のみを開設し、輸送費は 4 × 5 + 3 × 2 = 26 |
| 容量制約付き単段階 | 西に需要4、東に需要3。輸送費 4 × 1 + 3 × 2 = 10、開設固定費 4 + 6 = 10、合計20 |
| 二段階 | 工場 `f1`・`f2` と DC `dc1`・`dc2` を開設。四つの費用項目は順に22、7、10、12で、合計51 |

いずれも合成シナリオの `OPTIMAL` を確認済みです。Excel 資料の二段階モデルで提示された 2,193,900 は、元の費用・容量表が未提供のため再現未確認です。[実行・結果確認の手順](facility-location-guide.md)
