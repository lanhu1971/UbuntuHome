# SCM Optimization System

日本語 · [English_README](README.en.md)

配送拠点・顧客・車両のデータから、積載容量や配達時間帯を満たす配送経路を求めるプロトタイプです。道路上の距離と走行時間で選ばれる経路の違いも比較できます。

## STEP 6 · 統合 Web 画面のプレビュー（v1.0.0）

依存関係を導入した環境でリポジトリ直下から起動し、URL が表示されたら [SCM Console](http://127.0.0.1:8765/) を開きます。2案の計算に約20秒かかります。終了は Ctrl+C です。

```bash
python -m src.web
```

[日本語](http://127.0.0.1:8765/#ja) と [English](http://127.0.0.1:8765/#en) は画面右上で切り替えられます。計画と車両の選択は維持されます。独自の入力名と保存する JSON は翻訳しません。

時間重視と費用重視を切り替え、車両を選択して経路と訪問表を絞り込めます。選択中の計画は JSON で保存できます。既定は配送先12件、車両4台の架空の道路網です。DB・地図 API は不要です。費用設定付きの入力例は `--scenario tests/fixtures/delivery_objective_comparison.json` です。対応する道路網があれば `--road-network` を併用できます。`--html /tmp/scm-preview.html` で新規パスに単体 HTML を作成できます。両案と訪問先の座標が含まれます。

別の PC から同じ LAN 内で利用する場合は、[LAN 共有の手順](docs/web-ui-quickstart.md#lan-共有) を参照してください。

### 配送の入力条件を変更して再計算

ローカルの配送計画画面で **入力条件** を開きます。**配送センター** で全車両の出発・帰着拠点をまとめて変更できます。デモでは中央・西・東の3か所から選べます。車両別の設定では、出発と帰着を別々に指定できます。独自シナリオでは登録済みの拠点が候補になります。

配送先を選び、需要・作業時間（分）・作業開始時間帯（HH:MM）と、車両ごとの積載容量・固定費・走行単価（1分あたり）を変更できます。集荷と配送のペアは連動して選択され、ペアの数量は固定です。

- **車両追加** で名称を入力し、表で積載容量・費用・拠点を設定します。容量と費用の初期値は直前の計画の1台目と同じです。
- **拠点追加** または **配送先追加** で名称を入力し、図の青い点か一覧から位置を選びます。拠点には営業時間、配送先には作業開始時間帯を指定します。追加した拠点を使うには、出発・帰着センターに選んでください。配送先の需要と作業時間は表で変更できます。
- 追加は合計100件までです。地点追加には座標付き道路網の未使用地点が必要です。行列のみの入力でも車両は追加できます。追加内容は再計算した計画に引き継がれ、元のファイルや DB には書き込みません。

**2案を再計算** を押すと、OR-Tools が走行時間重視と車両費用重視の計画を約20秒で計算します。経路・KPI・訪問表を確認し、入力条件を再度開いて別の組み合わせも試せます。解が見つからない場合は前回の結果と編集内容を保持します。成功した直近8件はサーバー終了までメモリに保持します。**初期計画に戻る** で起動時の条件に戻れます。単体 HTML は閲覧専用です。

### 配送センター・配送先の住所と位置

**入力条件 → 住所・位置** で対象を選び、**住所・位置を変更** を開きます。住所は手入力し、変更の反映後に **2案を再計算** を押すと訪問表に表示されます。住所だけの変更では計算地点は変わりません。行列だけのシナリオでは住所のみ編集できます。

座標付き道路網がある場合は図や一覧で地点を変更できます。**Google マップで選択** で地図をクリックするか、**Google で住所検索** を押します。指定位置と最寄りの利用可能な道路地点の距離を確認し、**この道路地点を使う** を押してから反映してください。デモでは大阪周辺の架空の道路網を使うため、遠方の住所には対応しません。計算には道路網の地点を使い、Google の検索結果は保存しません。

地図表示・検索は有料の場合があります。住所検索は入力した住所を Google に送信します。ブラウザ用キーで Maps JavaScript API を許可し、住所検索には同じプロジェクトで [Geocoding API](https://developers.google.com/maps/documentation/javascript/geocoding) も有効にしてキーの許可対象に追加します。

### Google マップ

配送ルート欄で「模式図」「OpenStreetMap」と並ぶ **Google マップ** を選ぶと、計算済みの経路を画面内で重ねて表示できます。別タブ用のリンクとファイル保存は **道順・KML** から開きます。

- **道順を開く（拠点・配送先名付き）** は車両の全行程を別タブの SCM 画面で開きます。拠点・番号付きの配送先・予定時刻は背景地図の取得に失敗しても表示されます。計算済みの経路を重ねる Google 地図の読み込みには料金が発生する場合があります。
- 道順タブの **印刷・PDF 保存** で車両名、距離、出発から帰着までの全訪問先と予定時刻を印刷できます。地図は含みません。PDF にするにはブラウザの印刷先で PDF 保存を選びます。
- **Google で再検索** は最大3経由地ずつ座標を [Google マップ](https://developers.google.com/maps/documentation/urls/get-started) に送ります。道路経路と地点名は Google が決めます。
- **KML** は計算済みの車両別経路をマイマップ用に保存します。道路形状がない区間は直線になります。
- 選択時に自動表示するには、ローカルの `.env` に `GOOGLE_MAPS_BROWSER_KEY` を設定し、サーバーを再起動します。ブラウザに渡す専用キーは利用する API（Maps JavaScript API、住所検索時は Geocoding API）と `http://127.0.0.1:8765/*` に制限してください。別ポートなら変更します。`GOOGLE_MAPS_API_KEY` は流用しません。未設定時は手入力できます。地図の読み込みには料金が発生する場合があります。接続失敗時は模式図を表示します。

### OpenStreetMap 背景地図

ローカルサーバーで各図の上にある **OpenStreetMap** を選ぶと、地図を拡大・縮小・移動できます。初期表示の模式図と単体 HTML はオフラインで利用できます。地図を選択すると [OSM タイルサーバー](https://operations.osmfoundation.org/policies/tiles/) に表示範囲が伝わります。計画や名称は送信しません。デモは大阪周辺の仮位置です。割り当て線と出荷線は担当関係や物量を表します。独自の二段階入力では全工場・DC・顧客に WGS 84 の `lon`（経度）と `lat`（緯度）を数値で指定してください。座標がない場合は模式図を使えます。[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)

### 拠点配置

[拠点配置](http://127.0.0.1:8765/#facility-ja) で容量制約付きと P-Median を切り替えます。開設拠点を選ぶと担当顧客を絞り込めます。結果 JSON は選択モデルの全体を保存します。配送計画とは独立した合成例で、候補5拠点、顧客12件、P-Median の開設数は1～5です。独自入力は `python -m src.web --facility tests/fixtures/facility_scenario.json` の形式で、座標・容量・固定費・需要・全組み合わせの輸送単価・開設数 `p` を指定します。独自入力では指定した `p` だけを計算します。

### 二段階拠点配置

[二段階拠点配置](http://127.0.0.1:8765/#network-ja) では工場 → DC → 顧客の出荷フロー、開設判断、費用、出荷明細を確認できます。DC 別の絞り込み、未開設拠点の非表示、全体の結果 JSON 保存に対応します。既定の例は `tests/fixtures/two_echelon_scenario.json` です。同形式の独自入力は `python -m src.web --two-echelon path/to/scenario.json` で指定します。配送計画と単段階拠点配置の入力から独立しています。

ローカル版で **出荷・需要の入力条件** を開き、工場・物流センターの出荷上限と顧客ごとの需要を変更できます。**指定出荷量** を空欄にすると拠点ごとの総出荷量を最適化し、入力するとその数量に固定します。0 は出荷なしです。DC の上限が空欄の場合は総需要が上限です。小数も入力できます。総需要は正の値にしてください。

**再計算** を押すとフロー図、費用、出荷明細、ダウンロード用の結果が更新されます。解が得られない場合は前回の結果と編集中の値を保持します。**変更を取り消す** は直前の計算条件に、**初期条件に戻す** は起動時の入力値に戻します。変更はこのページ内でのみ有効で、再読み込みすると失われます。

## 開発環境

| 項目 | 確認値 |
| --- | --- |
| 最新の保存済みリリース | `v0.2.0` |
| OS | Ubuntu 24.04.4 LTS |
| Python | 3.12.3 |
| PostgreSQL サーバー | 16.15 |
| PostGIS 拡張 | 3.4.2 |
| 開発ツール | VS Code、Codex CLI、Claude Code（開発方針。ローカルの導入状況は未確認） |
| 主な Python 依存 | OR-Tools 9.15.6755、SQLAlchemy 2.0.54、psycopg 3.3.6、requests 2.34.2、python-dotenv 1.2.4 |

依存の固定バージョンは [requirements.txt](requirements.txt) を参照してください。実DBの定義と上記バージョンは 2026-12-06 に確認しました。

## システム構成

```mermaid
flowchart LR
    DB["PostgreSQL / PostGIS"] -->|"地点・需要・車両容量・時間窓"| PY["Python"]
    DB -->|"ST_Distance による距離行列"| PY
    PY -->|"地点の緯度・経度"| API["Google Routes API"]
    API -->|"道路距離 m・走行時間 s"| PY
    PY -->|"行列・制約"| SOLVER["OR-Tools Routing"]
    SOLVER --> CLI["経路と集計を標準出力"]
```

`solve_vrp.py` は PostGIS の測地距離を使います。道路経路を扱うプログラムは Google Routes API を使います。取得した行列はメモリ上で利用し、計算結果は標準出力に表示します。

## ディレクトリ構成

[MD File一覧と AI 向け開発文書の整理案](docs/markdown-files.md)

```text
scm-optimization/
├── README.md
├── SKILL.md                  # SCM 開発手順
├── AGENTS.md                 # Codex 向け指示
├── CLAUDE.md                 # Claude Code 向け指示
├── .gitignore
├── ROADMAP.md                # 段階別ロードマップと v0.2.0 計画
├── CHANGELOG.md              # リリース履歴
├── docs/                     # 設計・数理モデル・テスト仕様
├── requirements.txt
├── test_db.py
├── data/                     # QGIS と Google マップのサンプル
├── sql/
│   ├── create_tables.sql
│   ├── insert_sample_data.sql
│   └── migrations/          # 配送計画保存用のマイグレーション
├── tests/                    # STEP 2 の合成データとテスト
└── src/
    ├── integrations/        # Google API、共有 DB 接続
    ├── Vrp/             # STEP 1 の CVRP・VRPTW
    ├── delivery/            # STEP 2 の計画保存・可視化
    ├── FacLoca/            # STEP 3 の単段階・二段階拠点配置
    └── __init__.py            # src パッケージの定義
```

ローカルの `.env`、`.venv/`、`sql/backup/`、Python のキャッシュは Git の除外対象です。`data/` にファイルを置く場合は、顧客データなどをステージしないように確認してください。

`Vrp` は `integrations` を利用し、`delivery` は `Vrp` の VRPTW と `integrations` の DB 接続を利用します。`FacLoca` は他のパッケージに依存せず、OR-Tools と入力 JSON で動作します。リポジトリルートでは以下の `python -m src.…` 形式を使えます。

VS Code の「Python ファイルを実行」でも、`src/Vrp/solve_vrptw.py` などのファイルを直接起動できます。入力ファイルやモードを指定する場合は、統合ターミナルから下記の引数付きコマンドを使ってください。

`src/FacLoca/facility_location.py` を引数なしで起動すると、同梱の合成データで容量制約付き拠点配置を実行します。 結果の日本語要約とログ保存先はターミナルに表示されます。JSON は標準出力、要約は標準エラー出力です。ログは既定で一時フォルダーに作成し、引数付き実行では `--log /保存先/結果.log` で新しい保存先を選べます。

## 実DBの定義

`public` のアプリケーション用テーブルを読み取り専用で調査しました。下記の表で「NULL 可」と記載した列以外は NOT NULL です。

| テーブル | 列と型 |
| --- | --- |
| `depots` | `depot_id` serial PK、`depot_name` varchar(100)、`address` varchar(255) NULL 可、`location` geography(Point, 4326) |
| `customers` | `customer_id` serial PK、`customer_name` varchar(100)、`address` varchar(255) NULL 可、`demand` integer DEFAULT 0、`service_time` integer DEFAULT 0、`location` geography(Point, 4326)、`tw_start` integer DEFAULT 480、`tw_end` integer DEFAULT 1020 |
| `vehicles` | `vehicle_id` serial PK、`vehicle_name` varchar(100)、`capacity` integer、`start_depot_id` integer FK、`end_depot_id` integer FK |

- PK は B-tree インデックスを持ちます。ID の既定値には各テーブルのシーケンスを使います。
- `idx_depots_location` と `idx_customers_location` は各 `location` の GiST インデックスです。座標は WGS 84 の 2 次元点で、`ST_X` が経度、`ST_Y` が緯度です。
- 車両の `fk_vehicle_start_depot` と `fk_vehicle_end_depot` はいずれも `depots(depot_id)` を参照します。
- `customers_time_window_check` は `tw_start >= 0 AND tw_end <= 1440 AND tw_start <= tw_end` です。時間窓は午前0時からの分、`service_time` は作業時間の分です。

```mermaid
erDiagram
    DEPOTS ||..o{ VEHICLES : "出発拠点"
    DEPOTS ||..o{ VEHICLES : "帰着拠点"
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

[初期化 SQL](sql/create_tables.sql) には PostGIS の有効化、`tw_start`、`tw_end`、時間窓の CHECK 制約が含まれていません。新規 DB で VRPTW を使う場合は下記の補完手順が必要です。

## 環境構築

リポジトリルートで実行します。

```bash
sudo apt install python3-venv postgresql postgresql-16-postgis-3
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

次の例は同一ホストに新規の検証用 DB を作ります。既存 DB を調べる場合は接続設定だけを行い、初期化・投入 SQL は実行しないでください。例のロールと DB は未作成であることが前提です。

```bash
sudo systemctl start postgresql
sudo -u postgres createuser --pwprompt scm_app
sudo -u postgres createdb --owner=scm_app scm_sandbox
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d scm_sandbox -c 'CREATE EXTENSION postgis;'
psql -X -v ON_ERROR_STOP=1 -h localhost -U scm_app -d scm_sandbox -f sql/create_tables.sql
```

新規の `scm_sandbox` で VRPTW の定義を補完します。既存 DB への適用は個別の移行作業です。

```bash
psql -X -v ON_ERROR_STOP=1 -h localhost -U scm_app -d scm_sandbox <<'SQL'
ALTER TABLE public.customers
    ADD COLUMN tw_start integer NOT NULL DEFAULT 480,
    ADD COLUMN tw_end integer NOT NULL DEFAULT 1020,
    ADD CONSTRAINT customers_time_window_check
        CHECK (tw_start >= 0 AND tw_end <= 1440 AND tw_start <= tw_end);
SQL
```

デモデータが必要な場合だけ、使い捨ての `scm_sandbox` で次を実行します。`insert_sample_data.sql` は `TRUNCATE ... RESTART IDENTITY CASCADE` で既存行を削除し、外部キーで参照するテーブルにも影響し得ます。投入内容は拠点1件、顧客5件、車両2件です。補完済み DB では各顧客に既定の時間窓が入ります。

```bash
psql -X -v ON_ERROR_STOP=1 --single-transaction -h localhost -U scm_app -d scm_sandbox -f sql/insert_sample_data.sql
```

プロジェクトルートの `.env` に接続先を設定します。下記は先ほどの検証用 DB の設定例です。空欄にはローカルで値を設定し、ファイルのアクセス権限は `chmod 600 .env` で制限できます。

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=scm_sandbox
DB_USER=scm_app
DB_PASSWORD=
GOOGLE_MAPS_API_KEY=
```

## Google Routes API

Google Cloud プロジェクトで請求先を設定して Routes API を有効化し、Routes API に制限したキーを `GOOGLE_MAPS_API_KEY` に設定します。`computeRouteMatrix` に `DRIVE` と `TRAFFIC_UNAWARE` を指定して、距離（m）と時間（秒）の有向行列を取得します。コードは応答の出発地・目的地インデックスでセルを埋め、同一地点の対角セルを 0 とします。小数秒は切り上げます。

拠点を含む地点数を <i>n</i> とすると、リクエストは <i>n</i><sup>2</sup> 要素です。実装の範囲は 2～25 地点、最大625要素です。確認プロンプトがあるプログラムは、要素数と座標の送信可否を確認してから `yes` を入力してください。`src.integrations.test_google_routes` は実行時に確認なしで固定座標の1要素を送るため、通常のテストでは実行しません。[Google の Routes API ドキュメント](https://developers.google.com/maps/documentation/routes/compute_route_matrix)

## CVRP・VRPTW の数理モデル

デポを 0、顧客を <i>i</i> = 1,…,<i>n</i>、車両を <i>k</i>、辺 <i>i</i> → <i>j</i> を車両 <i>k</i> が使うとき <i>x</i><sub>ijk</sub> = 1 とします。需要を <i>q</i><sub>i</sub>、車両容量を <i>Q</i><sub>k</sub>、辺コストを <i>c</i><sub>ij</sub> とします。

```math
\min \sum_{k,i,j} c_{ij}x_{ijk}
```

顧客の出辺は全車両を通じて1本（∑<sub>k,j</sub><i>x</i><sub>ijk</sub> = 1）で、車両ごとに各顧客の入辺と出辺が釣り合います。使用車両の経路はデポから出発してデポに戻り、デポにつながらない部分巡回は許しません。容量制約は ∑<sub>i&gt;0,j</sub> <i>q</i><sub>i</sub> <i>x</i><sub>ijk</sub> ≤ <i>Q</i><sub>k</sub> です。実装では OR-Tools の RoutingModel と Capacity 次元で経路・容量を扱います。

- **CVRP**（容量制約付き配送経路問題）では、PostGIS 版の <i>c</i><sub>ij</sub> は四捨五入した測地距離（m）です。比較版は同一の Google 行列を使って、道路距離（m）と走行時間（秒）を別々に最小化します。
- **VRPTW**（時間窓付き配送経路問題）では、Google の秒数を辺ごとに分へ切り上げた <i>t</i><sub>ij</sub> を目的関数のコストに使います。顧客の作業開始時刻を <i>T</i><sub>i</sub>、作業時間を <i>s</i><sub>i</sub>、時間窓を [<i>a</i><sub>i</sub>, <i>b</i><sub>i</sub>] とすると、<i>a</i><sub>i</sub> ≤ <i>T</i><sub>i</sub> ≤ <i>b</i><sub>i</sub> です。使う辺では <i>T</i><sub>j</sub> = <i>T</i><sub>i</sub> + <i>s</i><sub>i</sub> + <i>t</i><sub>ij</sub> + <i>w</i><sub>i</sub>、待ち時間 0 ≤ <i>w</i><sub>i</sub> ≤ 540 とします。車両ごとのデポ出発・帰着は 08:00～17:00 で、コードは出発・帰着時刻を Time 次元の finalizer で最小化します。作業と待ち時間は時刻の制約に反映され、目的関数は走行時間の合計です。

CVRP は5秒、VRPTW は10秒の探索時間制限で、いずれも Guided Local Search を使用します。出力は制限時間内に得られた解で、最適性の保証はありません。PostGIS 版は最小 ID のデポを全車両に使います。Google 行列を使う処理は拠点1件を要求し、比較版と VRPTW では全車両の出発・帰着拠点 ID が1である必要があります。

## 実行方法

仮想環境を有効にした状態でリポジトリルートから実行します。STEP 2 のレポートは後述の専用コマンドで生成します。

| コマンド | 処理 | 外部 API |
| --- | --- | --- |
| `python test_db.py` | PostgreSQL 接続と PostGIS 関数を確認 | なし |
| `python -m src.Vrp.solve_vrp` | PostGIS 距離で CVRP を解く | なし |
| `python -m src.integrations.google_matrix` | 道路距離・走行時間行列を表示 | `yes` で呼び出し |
| `python -m src.Vrp.compare_vrp` | 道路距離最小と走行時間最小を比較 | `yes` で1回取得 |
| `python -m src.Vrp.solve_vrptw` | 容量と時間窓を制約に走行時間を最小化 | `yes` で呼び出し |
| `python -m src.integrations.test_google_routes` | 固定座標1組で疎通確認 | 即時呼び出し |

## v0.2.0 配送計画レポート

独立に作成した、保存・表示の権限がある行列から VRPTW を解きます。サンプルは合成データです。ローカル HTML と GeoJSON の生成に API キーや DB 接続は不要です。

```bash
scm_report_dir=$(mktemp -d)
python -m src.delivery.delivery_plan solve tests/fixtures/delivery_scenario.json "$scm_report_dir/plan"
```

- `report.html` をブラウザーで開くと、訪問順の略図、車両別スケジュール、走行・待機・作業のガントチャート、走行距離・時間・積載率が表示されます。
- `solve` と `export` は出力先に `delivery.kml` も生成します。Google マイマップで表示するには、訪問先名や座標を外部に保存できることを確認し、Google ドライブにアップロードしてレイヤの「インポート」→「Google ドライブ」から選択します。地点には訪問順と到着時刻、区間には GeoJSON と同じ経路を出力します。ファイル生成時に Google API は呼びません。
- `stops.geojson` と `routes.geojson` を QGIS のベクターレイヤーとして読み込みます。座標は WGS 84（EPSG:4326）の経度・緯度です。車両 ID と訪問順・区間の属性を使えます。道路座標があれば道路に沿った経路を使い、なければ地点間を直線で結びます。
- QGIS 3.34.4 で確認済みです。「レイヤ」→「レイヤを追加」→「ベクタレイヤを追加」から両 GeoJSON を読み込み、属性テーブルで車両 ID と訪問順を確認できます。
- `plan.json` は保存用の計画データと同じ構造です。出力先は既存の親ディレクトリ内に作成します。実業務データの出力先は Git 管理外に指定してください。

入力 JSON の `nodes` はデポ ID 1 を先頭に並べ、顧客 ID が重複しないようにします。`vehicles` は出発・帰着デポ ID を指定します。`distance_m` と `duration_s` はノード順の正方行列、対角は 0 です。距離は m、走行時間は秒、時間窓と作業時間は分です。`input_source` の `independent` は、利用権限のある独立した行列を示します。Google の行列をこの入力に転用せず、別途適用される条件を確認してください。[Google Routes API のポリシー](https://developers.google.com/maps/documentation/routes/policies)

### PostgreSQL への保存と再出力

新規の検証用 DB で SQL マイグレーションを適用し、`.env` をその接続先に設定します。既存 DB に適用する場合は個別に承認を得てください。保存には `public.delivery_plans` の INSERT と SELECT 権限、再出力には SELECT 権限が必要です。

```bash
psql -X -v ON_ERROR_STOP=1 -h localhost -U scm_app -d scm_sandbox -f sql/migrations/002_delivery_plans.sql
python -m src.delivery.delivery_plan solve tests/fixtures/delivery_scenario.json "$scm_report_dir/saved" --save
```

表示された計画 ID を指定して再出力します。

```bash
python -m src.delivery.delivery_plan export PLAN_ID "$scm_report_dir/reloaded"
```

同じ内容の計画を保存すると同じ計画 ID になります。保存はトランザクション内で実行し、同じ ID の保存で行は重複しません。

## v0.5.0 道路ネットワーク（開発中）

合成の有向道路ネットワークから、禁止ターンと U ターン禁止を反映した距離・走行時間行列を生成します。入力の `stop_nodes` の順に行列を出力します。到達できない区間は `null` とし、`unreachable_pairs` に0始まりの行・列を出力します。

```bash
python -m src.road_network.matrix tests/fixtures/road_network.json
```

配送地点の `road_node_id` を道路ノードに対応づけ、`--road-network` を指定すると、その道路から作成した行列で配送を計算できます。合成例の往復距離は1,000 mです。到達不能な区間は配車候補から除外され、他の区間で配送計画が成立すれば計算を続けます。道路ノードの座標がある場合は、HTML と GeoJSON に道路に沿った経路を出力します。座標を省略すると従来どおり訪問地点を結ぶ直線を表示します。

```bash
scm_road_dir=$(mktemp -d)
python -m src.delivery.delivery_plan solve tests/fixtures/road_delivery_scenario.json "$scm_road_dir/plan" \
  --road-network tests/fixtures/road_network.json
```

配送地点への進入方向を制限するには、道路 JSON に `stop_approaches: {"east": ["detour"]}` のように、到着地点と許可する直前の道路ノードを指定します。左側配送では、現地で使用可能と確認した進入方向をこの設定に入れます。

[実道路データと経路エンジンの比較](docs/design.md#実道路データと経路エンジンの比較)を参照できます。

## v0.4.0 複数デポの配送計画（開発中）

配送入力 JSON に `depot_ids` を記載すると、車両ごとに出発・帰着デポ、容量を指定できます。各デポの時間窓は `nodes` で指定します。 車両の `shift: [開始, 終了]` は午前0時からの分で指定し、顧客の `allowed_vehicle_ids` は担当可能な車両 ID の一覧です。どちらも省略できます。

```bash
scm_multi_dir=$(mktemp -d)
python -m src.delivery.delivery_plan solve tests/fixtures/multi_depot_scenario.json "$scm_multi_dir/plan"
```

総車両費用を最小化するには、入力の `objective` を `vehicle_cost` にし、全車両に共通の最小通貨単位で `fixed_cost` と `cost_per_driving_minute` を設定します。費用内訳は計画 JSON、総費用は HTML レポートで確認できます。

集荷と配送を組み合わせるには、`pickup_deliveries` に `{"pickup_id": 2, "delivery_id": 3, "quantity": 4}` のようなペアを指定します。両地点の `demand` は 0 とします。計画 JSON の `load_after` で各地点の作業後の積載量を確認できます。

同じ車両・顧客・制約で走行時間最小化と車両費用最小化を比較できます。両案の費用を同じ単価で集計し、距離・時間・費用の差分を JSON に出力します。

```bash
python -m src.delivery.compare_plans tests/fixtures/delivery_objective_comparison.json
```

## v0.3.0 拠点配置最適化（開発中）

[VS Code での拠点配置最適化の利用手順](docs/facility-location-guide.md)

合成シナリオから開設拠点と顧客の割り当てを求め、JSON を標準出力に出します。DB 接続や外部 API は不要です。

```bash
python -m src.FacLoca.facility_location tests/fixtures/facility_scenario.json --mode p-median
python -m src.FacLoca.facility_location tests/fixtures/facility_scenario.json --mode capacitated
```

`p-median` は開設数 `p` を固定し、需要で重み付けした輸送費を最小化します。`capacitated` は拠点容量を守り、輸送費と拠点固定費の合計を最小化します。詳細は[拠点配置モデル](docs/design.md#拠点配置モデルv030)を参照してください。

### 工場 → DC → 顧客の二段階拠点配置

工場と DC の開閉を二値変数、区間出荷量を連続変数として、OR-Tools の SCIP で固定費と輸送費を最小化します。顧客需要は複数 DC から満たせます。

```bash
python -m src.FacLoca.scm_solver_examples network tests/fixtures/two_echelon_scenario.json
```

合成シナリオの最適費用は 51 です。内訳は工場固定費 22、DC 固定費 7、入荷輸送費 10、出荷輸送費 12 です。Excel 資料の 6 工場・3 DC・3 顧客の最適値は、元の費用・容量表が未提供のため未検証です。[二段階拠点配置モデル](docs/design.md#二段階拠点配置モデル)

### Facility Location Problem の数理モデル

**単段階（候補拠点 → 顧客）**<br>
顧客 <i>i</i> の需要を <i>q</i><sub>i</sub>、拠点 <i>j</i> から顧客 <i>i</i> への単位輸送費を <i>c</i><sub>ij</sub>、拠点固定費を <i>f</i><sub>j</sub>、容量を <i>Q</i><sub>j</sub> とします。二値変数 <i>y</i><sub>j</sub> は拠点の開設、<i>x</i><sub>ij</sub> は顧客の割り当てです。共通制約 ∑<sub>j</sub> <i>x</i><sub>ij</sub> = 1 と <i>x</i><sub>ij</sub> ≤ <i>y</i><sub>j</sub> により、各顧客の全需要を一つの開設拠点に割り当てます。

```math
\begin{aligned}
\text{P-median:}\quad &\min \sum_{i,j} q_i c_{ij}x_{ij},\\
&\sum_j y_j = p,\\
\text{Capacitated:}\quad &\min \left(\sum_{i,j} q_i c_{ij}x_{ij}+\sum_j f_j y_j\right),\\
&\sum_i q_i x_{ij} \le Q_j y_j \quad \forall j.
\end{aligned}
```

P-Median は開設数 <i>p</i> を固定します。容量制約付きモデルは、拠点容量の範囲で開設と割り当てを同時に決めます。どちらも OR-Tools CP-SAT で解きます。[単段階モデルの詳細](docs/design.md#拠点配置モデルv030)

**二段階（工場 → DC → 顧客）**<br>
<i>u</i><sub>i</sub>, <i>v</i><sub>j</sub> は工場 <i>i</i> と DC <i>j</i> の開設を表す二値変数です。<i>x</i><sub>ij</sub> は工場から DC への出荷量、<i>z</i><sub>jk</sub> は DC から顧客 <i>k</i> への出荷量で、どちらも非負の連続変数です。<i>F</i><sub>i</sub>, <i>G</i><sub>j</sub> は開設固定費、<i>a</i><sub>ij</sub>, <i>b</i><sub>jk</sub> は区間ごとの単位輸送費です。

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

制約は順に工場容量 <i>A</i><sub>i</sub>、顧客需要 <i>d</i><sub>k</sub> の充足、DC の入出荷一致、DC の有効容量 <i>B</i><sub>j</sub> を表します。DC の容量を省略した場合、<i>B</i><sub>j</sub> には総需要を使います。顧客の需要は複数の DC から満たせます。この混合整数線形計画は OR-Tools SCIP で解きます。[二段階モデルの詳細](docs/design.md#二段階拠点配置モデル)

## テスト方法

通常の確認は API 呼び出しなしで行えます。

```bash
python -m pip check
python -m compileall -q test_db.py src
PGOPTIONS='-c default_transaction_read_only=on' python test_db.py
PGOPTIONS='-c default_transaction_read_only=on' python -m src.Vrp.solve_vrp
printf 'no\n' | PGOPTIONS='-c default_transaction_read_only=on' python -m src.Vrp.solve_vrptw
```

最後のコマンドは DB から時間窓を読み、課金確認で終了します。比較版や行列表示も `no` で入力読込まで確認できます。DB テストの出力には接続先 DB 名やロール名が、配送プログラムの出力には地点名などが含まれ得るため、共有前に確認してください。VRPTW の計算を単体で確認するには `solve_vrptw()` に合成ノード、車両、秒の行列を渡します。行列処理のテストには `requests.post` のモックを使えます。通常のテストは下記のコマンドで `tests/` に限定します。

STEP 2 の自動テストは実 API を呼び出しません。

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

DB 保存テストを含める場合は、専用の空のテスト DB に `002_delivery_plans.sql` を適用し、テスト実行時だけ `SCM_TEST_DATABASE_URL` を指定してください。このテストは計画を実際に INSERT するため、共有 DB には向けないでください。

## Git・GitHub

[GitHub リポジトリ](https://github.com/lanhu1971/UbuntuHome) の既定の作業対象は `main`、公開済みタグは `v0.1.0` と `v0.2.0` です。変更前に `git status -sb` と `git log -5 --oneline` を確認し、必要に応じて `git fetch origin` でリモートとの差を確認します。コミット前には `git diff` と追加予定のファイルをレビューし、`git check-ignore .env .venv sql/backup/` と `git ls-files` で機密ファイルの除外を確認します。

承認後に対象ファイルを明示して `git add` し、`git diff --cached` で内容を確認して `git commit` します。`git push origin main` の後は `git ls-remote origin refs/heads/main` をローカルのコミット ID と比較します。強制 push や既存タグの移動は禁止です。

GitHub の文書は日本語版と英語版を同じ変更で更新します。環境構築、実装、ロードマップ、リリース情報が変わる場合は両方に反映し、言語切替リンクを確認してから公開します。

## 開発ロードマップ

STEP は開発の実施順です。v0.2.0 の完了後は、v0.3.0 の拠点配置最適化を優先します。

| STEP | バージョン | 目標 |
| --- | --- | --- |
| 1 | v0.1.0 | 開発環境と配送最適化 |
| 2 | v0.2.0 | 配送計画の可視化 |
| 3 | v0.3.0 | 拠点配置最適化 |
| 4 | v0.4.0 | 高度な配送最適化 |
| 5 | v0.5.0 | 道路ネットワーク最適化 |
| 6 | v1.0.0 | SCM 統合 Web システム |

[ロードマップと v0.2.0 開発計画](ROADMAP.md)、[変更履歴](CHANGELOG.md)、[設計・テスト仕様](docs/design.md)、[開発ログ](docs/development-log.md)を参照してください。

AI エージェント向けの手順は [SKILL.md](SKILL.md)、ツール別の指示は [AGENTS.md](AGENTS.md) と [CLAUDE.md](CLAUDE.md) を参照してください。
