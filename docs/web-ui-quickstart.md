# SCM Console 初回セットアップガイド

[日本語](#日本語) ・ [English](#english)

## 日本語

[公開リポジトリ](https://github.com/lanhu1971/UbuntuHome/tree/develop) から開発版を取得し、自分の PC で配送計画・拠点配置・二段階拠点配置を操作する手順です。**GitHub の既定ブランチは `main` です。現在の Web UI を試すには `develop` を指定してください。**

同梱の合成データと模式図を使います。GitHub へのログイン、PostgreSQL・PostGIS の構築、SQL の実行、`.env`、Google API キーは不要です。外部地図を選ばずに全手順を確認できます。

### 1. Ubuntu に必要なツールを用意する

対象は Ubuntu 24.04、Bash、Python 3.12、同じ PC 上のブラウザです。初回の取得とインストールにはインターネット接続が必要です。以下はターミナルで上から順に実行します。ツールが揃っていれば `sudo apt` の2行は省略できます。

```bash
sudo apt update
sudo apt install git python3 python3-venv curl
git --version
python3 --version
```

### 2. GitHub から開発版を取得する

以下はホームディレクトリに `scm-optimization` を新規作成する例です。同名の作業フォルダーがある場合は、別の名前で取得するか、既存の開発版なら手順7を参照してください。

```bash
cd "$HOME"
git clone --branch develop --single-branch https://github.com/lanhu1971/UbuntuHome.git scm-optimization
cd scm-optimization
git status -sb
git rev-parse --short HEAD
```

`## develop...origin/develop` と短いコミット ID が表示されます。以降は `requirements.txt` と `src/` があるこのフォルダーで作業します。

### 3. 専用の Python 環境を作る

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

最後に `No broken requirements found.` と出れば依存関係の確認は完了です。OR-Tools などの計算用ライブラリもこの手順で入ります。

### 4. Web テストを実行してサーバーを起動する

```bash
python -m unittest discover -s tests -p 'test_web*.py'
```

配送計画のログも出ます。テストの集計が `OK` であることを確認します。検証時は23件でした。続いて同じターミナルで起動します。

```bash
python -m src.web
```

初期の配送2案を計算するため、起動には約20秒かかります。**ターミナルに `http://127.0.0.1:8765/` が表示されてから** [SCM Console 日本語版](http://127.0.0.1:8765/#ja) を開きます。使用中はこのターミナルを開いたままにします。URL はサーバーを起動した PC 専用です。

必要なら別のターミナルで応答を確認します。画面の確認にはブラウザも使ってください。

```bash
curl -fsS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8765/
```

期待値は `HTTP 200` です。

### 5. ブラウザで3画面を確認する

以下は起動オプションを付けずに同梱デモを使った場合の値です。各画面の入力は独立しています。

#### A. 配送計画

1. [配送計画](http://127.0.0.1:8765/#ja) で「入力条件」を開き、配送先12件、需要24、総容量44を確認します。「走行時間重視」と「車両費用重視」を切り替えて、経路図と車両ごとの配車状況を確認します。
2. 「全件選択」を解除し、**北西倉庫**と**北町店**の2件だけを選択します。北西倉庫の需要を3、配送車01の積載容量を6に変更します。
3. 「2案を再計算」を押します。約20秒後、**2件・需要5・総容量40** になり、どちらの案の訪問表にも選択した2件が表示されれば成功です。出発・帰着の拠点は件数に含みません。時間制限付きの探索なので、車両の割り当てや訪問順は変わることがあります。
4. 「初期計画に戻る」で起動時の画面へ戻ります。[配送計画の画面例](images/scm-demo/delivery-ja.png)

#### B. 拠点配置

[拠点配置](http://127.0.0.1:8765/#facility-ja) でモデルを切り替えます。

| 操作 | 確認する結果 |
| --- | --- |
| 「容量制約付き」を選択 | 西・北・東の3拠点が開設され、輸送費507、固定費380、目的関数値 **887** |
| 「P-Median」で開設数を2に設定 | 西・東の2拠点が開設され、輸送費 **567**。固定費は対象外 |

[拠点配置の画面例](images/scm-demo/facility-ja.png)

#### C. 二段階拠点配置

1. [二段階拠点配置](http://127.0.0.1:8765/#network-ja) で総需要10、総費用 **51** を確認します。
2. 「出荷・需要の入力条件」を開き、工場 `f1` の**指定出荷量**に4、物流センター `dc1` の**指定出荷量**に3、顧客 `a` の需要に6を入力します。出荷上限はそのままにし、他の指定出荷量は空欄にします。
3. 「再計算」を押し、**総需要9、総費用61** と、`f1` から `dc2` への出荷1を確認します。
4. 「初期条件に戻す」→「再計算」で総費用51に戻れば成功です。[入力画面](images/scm-demo/inputs-ja.png) ・ [結果画面](images/scm-demo/network-ja.png)

### 6. 停止と次回の起動

残したい計算結果は停止前に各画面の JSON ボタンで保存します。配送の再計算結果は直近8件をサーバー終了まで保持します。二段階の入力変更はページを再読み込みすると失われます。

サーバーのターミナルで **Ctrl+C** を押します。仮想環境を抜けるには `deactivate` を実行します。次回は次の3行で起動できます。

```bash
cd "$HOME/scm-optimization"
source .venv/bin/activate
python -m src.web
```

### 7. 後日、開発版を更新する

サーバーを停止してから実行します。まずブランチと手元の変更を確認します。

```bash
cd "$HOME/scm-optimization"
git status -sb
```

`develop` で未保存の変更や独自コミットがない場合の更新手順です。別ブランチで作業中の場合や変更を残したい場合は、手順2から別フォルダーに取得できます。

```bash
git pull --ff-only origin develop
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m unittest discover -s tests -p 'test_web*.py'
python -m src.web
```

### 8. うまく動かないとき

| 症状 | 確認と対処 |
| --- | --- |
| `No module named src.web` | `pwd` と `git branch --show-current` を確認し、開発版のルートで実行します。 |
| 仮想環境を作れない、依存モジュールが見つからない | `python3-venv` の導入と Python 3.12 を確認し、手順3を実行します。`which python` の末尾は `.venv/bin/python` です。 |
| `Address already in use` | `python -m src.web --port 18765` で別のポートを使います。[代替 URL](http://127.0.0.1:18765/#ja) から開き、画面上のタブで移動します。応答確認も同じポートに変更します。 |
| 接続が拒否される | サーバーのターミナルで起動完了 URL とエラーの有無を確認します。停止済みなら手順6で再起動します。 |
| 入力条件が表示されない | 単体 HTML は閲覧専用です。起動中のサーバーの URL を開き、ページを再読み込みします。 |
| 地図のキーを求められる | 「模式図」を選びます。Google マップの表示や住所検索には別途設定が必要で、課金される場合があります。[任意の地図設定](../README.md#google-マップ) |

**検証範囲**　2026年12月15日、Ubuntu 24.04.4 LTS・Python 3.12.3・Chrome で `develop` の `fc35a43` を新規取得し、仮想環境作成、依存導入、Web テスト、HTTP 200、3画面と再計算を確認しました。既存サーバーと分けるため検証には18765番を使いました。OS パッケージは導入済みでした。Windows と macOS での実行は未確認です。

[開発経緯とデモの解説](scm-development-story.md#日本語) ・ [README](../README.md) ・ [English](#english)

---

## English

### SCM Console · First-time setup

Get the development version from the [public repository](https://github.com/lanhu1971/UbuntuHome/tree/develop) and try delivery planning, facility location and two-echelon planning on your computer. **GitHub defaults to `main`. Select `develop` for the current Web UI.**

The bundled demo uses synthetic data and local diagrams. You can finish all checks without signing in to GitHub, setting up PostgreSQL or PostGIS, running SQL, creating a `.env` file or obtaining Google API keys. Leave external maps off.

### 1. Prepare Ubuntu

These instructions use Ubuntu 24.04, Bash, Python 3.12 and a browser on the same computer. The initial download and installation require internet access. Run the commands in order in a terminal. Skip the two `sudo apt` commands if the tools are already installed.

```bash
sudo apt update
sudo apt install git python3 python3-venv curl
git --version
python3 --version
```

### 2. Clone the development branch

This example creates a new `scm-optimization` folder in your home directory. If it already exists, use a different folder name or see step 7 for an existing development checkout.

```bash
cd "$HOME"
git clone --branch develop --single-branch https://github.com/lanhu1971/UbuntuHome.git scm-optimization
cd scm-optimization
git status -sb
git rev-parse --short HEAD
```

Expect `## develop...origin/develop` and a short commit ID. Continue in this folder, which contains `requirements.txt` and `src/`.

### 3. Create a dedicated Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

The final command should print `No broken requirements found.` This step also installs OR-Tools and the other computation libraries.

### 4. Run the Web tests and start the server

```bash
python -m unittest discover -s tests -p 'test_web*.py'
```

Delivery logs also appear. Check for `OK` in the test summary. The verified revision ran 23 tests. Start the server in the same terminal.

```bash
python -m src.web
```

The two initial delivery plans take about 20 seconds to calculate. **Wait for the terminal to print `http://127.0.0.1:8765/`**, then open [SCM Console in English](http://127.0.0.1:8765/#en). Keep the terminal open while using the application. This URL works on the computer running the server.

Optionally check the HTTP response in a second terminal. Use the browser for the interface checks as well.

```bash
curl -fsS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8765/
```

Expect `HTTP 200`.

### 5. Check the three screens in a browser

These values apply to the bundled demo with no custom input options. Each screen has independent inputs.

#### A. Delivery planning

1. Open [Delivery plan](http://127.0.0.1:8765/#en) and expand **Delivery inputs**. Check for 12 stops, demand of 24 and total capacity of 44. Switch between **Driving time** and **Vehicle cost** to see the routes and fleet assignments.
2. Clear **Select all** and select only **NW Depot** and **North Store**. Change demand for NW Depot to 3 and the capacity of Vehicle 01 to 6.
3. Click **Recalculate both plans**. After about 20 seconds, check for **2 stops, demand of 5 and capacity of 40**. Both schedules should include the two selected stops. Start and return depots do not count as stops. Vehicle assignments and visit order can vary because the search has a time limit.
4. Click **Initial plan** to return to the startup screen. [Delivery screenshot](images/scm-demo/delivery-en.png)

#### B. Facility location

Switch models in [Facility location](http://127.0.0.1:8765/#facility-en).

| Action | Expected result |
| --- | --- |
| Select **Capacitated** | West, North and East open. Transport cost is 507, fixed cost is 380 and the objective value is **887**. |
| Select **P-Median** with 2 sites | West and East open. Transport cost is **567**. Fixed costs are excluded. |

[Facility screenshot](images/scm-demo/facility-en.png)

#### C. Two-echelon facility location

1. Open [Two-echelon](http://127.0.0.1:8765/#network-en). Check for total demand of 10 and total cost of **51**.
2. Expand **Shipment and demand inputs**. Set **Fixed shipment** to 4 for factory `f1` and 3 for DC `dc1`. Set demand for customer `a` to 6. Keep capacities unchanged and leave the other fixed shipment fields blank.
3. Click **Recalculate**. Confirm **total demand of 9, total cost of 61** and a shipment of 1 unit from `f1` to `dc2`.
4. Click **Restore initial inputs** and then **Recalculate**. Total cost should return to 51. [Input screenshot](images/scm-demo/inputs-en.png) · [Result screenshot](images/scm-demo/network-en.png)

### 6. Stop and restart

Before stopping, download any results you want to keep using the JSON button in each view. The server retains the latest eight delivery runs until shutdown. Reloading the page clears two-echelon edits.

Press **Ctrl+C** in the server terminal. Run `deactivate` to leave the virtual environment. To start again, run these three commands.

```bash
cd "$HOME/scm-optimization"
source .venv/bin/activate
python -m src.web
```

### 7. Update an existing checkout

Stop the server, then check the branch and local changes.

```bash
cd "$HOME/scm-optimization"
git status -sb
```

If you are on `develop` with no local changes or local commits, update as follows. If you are working on another branch or want to preserve local work, you can clone into a separate folder following step 2.

```bash
git pull --ff-only origin develop
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m unittest discover -s tests -p 'test_web*.py'
python -m src.web
```

### 8. Troubleshooting

| Symptom | What to check |
| --- | --- |
| `No module named src.web` | Check `pwd` and `git branch --show-current`. Run from the root of the development checkout. |
| Virtual environment creation fails or a module is missing | Check that `python3-venv` is installed and Python is 3.12. Repeat step 3. The output of `which python` should end in `.venv/bin/python`. |
| `Address already in use` | Run `python -m src.web --port 18765`. Open the [alternate URL](http://127.0.0.1:18765/#en) and use the tabs to navigate. Use the same port for the HTTP check. |
| Connection refused | Check the server terminal for the startup URL or errors. If the server stopped, restart it using step 6. |
| Input controls are missing | Standalone HTML is read-only. Open the running server’s URL and reload the page. |
| A map asks for a key | Select **Diagram**. Google Maps and address searches require separate configuration and may incur charges. [Optional map settings](../README.en.md#google-maps) |

**Verification scope**　On December 15, 2026, we cloned `develop` at `fc35a43` on Ubuntu 24.04.4 LTS with Python 3.12.3 and Chrome. We verified environment creation, dependency installation, Web tests, HTTP 200, all three screens and recalculation. We used port 18765 to avoid an existing server. OS packages were already installed. Windows and macOS remain unverified.

[Development story and demo results](scm-development-story.md#english) · [README](../README.en.md) · [日本語](#日本語)
