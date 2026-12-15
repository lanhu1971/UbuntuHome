# SCM Console 初回セットアップガイド

[日本語](#日本語) ・ [English](#english)

## 日本語

[公開リポジトリ](https://github.com/lanhu1971/UbuntuHome/tree/develop) から開発版を取得し、自分の PC で配送計画・拠点配置・二段階拠点配置を操作する手順です。**GitHub の既定ブランチは `main` です。現在の Web UI を試すには `develop` を指定してください。**

同梱の合成データと模式図を使います。GitHub へのログイン、PostgreSQL・PostGIS の構築、SQL の実行、`.env`、Google API キーは不要です。外部地図を選ばずに全手順を確認できます。

> **当該開発者は Windows・macOS での環境構築および動作を検証していません。以下は参考手順です。動作は保証しません。導入・実行は利用者ご自身の責任で行ってください。**

Ubuntu は手順1から、[Windows（PowerShell）](#windows-powershell) と [Mac（ターミナル）](#mac-terminal) は各 OS の手順から開始し、起動後に共通の手順5へ進みます。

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

初期の配送2案を計算するため、起動には約20秒かかります。**ターミナルに `http://127.0.0.1:8765/` が表示されてから** [SCM Console 日本語版](http://127.0.0.1:8765/#ja) を開きます。使用中はこのターミナルを開いたままにします。この URL はサーバーを起動した PC 専用です。別の PC から利用する場合は [LAN 共有](#lan-共有) を参照してください。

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

**検証範囲**　2026年12月15日、Ubuntu 24.04.4 LTS・Python 3.12.3・Chrome で `develop` の `fc35a43` を新規取得し、仮想環境作成、依存導入、Web テスト、HTTP 200、3画面と再計算を確認しました。既存サーバーと分けるため検証には18765番を使いました。OS パッケージは導入済みでした。Windows と macOS は当該開発者による検証の対象外です。

### LAN 共有

同じ LAN の別の PC から操作する場合は、サーバー側だけで環境を構築します。ブラウザ側に Python は不要です。**認証なしの HTTP で、許可範囲の端末から閲覧・再計算が可能です。信頼できる LAN で合成データを使用し、機密情報や API キーを入力しないでください。**

1. Ubuntu のサーバーで `ip -br -4 addr` を実行し、使用中の Wi-Fi または有線 LAN の IPv4 アドレスと接頭辞を確認します。以下では例として `192.168.1.20/24` を使います。
2. プロジェクト直下で仮想環境を有効にし、`python -m src.web --lan 192.168.1.20/24` を実行します。必ず実際のアドレスと接頭辞に置き換えてください。通常のローカル版を残す場合は別のターミナルで起動できます。計画の履歴は別々です。
3. 起動後、別の PC で `http://192.168.1.20:8765/#ja` の IP を置き換えて開きます。URL に `/24` は付けません。`127.0.0.1` は各 PC 自身を指します。画面上のタブを使って移動してください。LAN 版ではサーバーの Google マップ用キーを配信しません。
4. 接続できない場合は IP の変更、同一サブネットかどうか、ゲスト Wi-Fi の端末間通信制限、サーバーのファイアウォールで TCP 8765 が許可されているかを確認します。共有を終了するには LAN 版を起動したターミナルで Ctrl+C を押します。

### Windows PowerShell

> **当該開発者は Windows・macOS での環境構築および動作を検証していません。以下は参考手順です。動作は保証しません。導入・実行は利用者ご自身の責任で行ってください。**

[Git for Windows](https://git-scm.com/downloads/win) と [Windows 版 Python 3.12](https://docs.python.org/ja/3.12/using/windows.html)（64ビット、Python ランチャー付き）を用意します。以下は x64 環境を想定しています。PowerShell を開き、1行ずつ実行してください。ホームに `scm-optimization` がある場合は別の名前を使い、以後のパスも合わせます。

```powershell
git --version
py -3.12 --version
Set-Location -Path $HOME
git clone --branch develop --single-branch https://github.com/lanhu1971/UbuntuHome.git scm-optimization
Set-Location -Path .\scm-optimization
git status -sb
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_web*.py'
.\.venv\Scripts\python.exe -m src.web
```

- `py` が見つからない場合はランチャーの導入を確認し、PowerShell を開き直します。`python --version` が 3.12 系を示す場合は `py -3.12` の代わりに `python` を使えます。
- [仮想環境の Python](https://docs.python.org/ja/3.12/library/venv.html) を直接実行するので、`Activate.ps1` の実行や PowerShell の実行ポリシー変更は不要です。Ubuntu 用の `sudo apt` と `source` は使いません。
- `pip check` とテストが成功し、起動 URL が表示されたら [日本語画面](http://127.0.0.1:8765/#ja) を開き、[手順5](#5-ブラウザで3画面を確認する) に進みます。応答確認には別の PowerShell で `(Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8765/').StatusCode` を実行し、`200` を確認します。

停止は **Ctrl+C** です。次回は次の2行で起動します。

```powershell
Set-Location -Path "$HOME\scm-optimization"
.\.venv\Scripts\python.exe -m src.web
```

更新時は停止後にプロジェクトのフォルダーで `git status -sb` を確認し、変更のない `develop` なら `git pull --ff-only origin develop` を実行します。初回手順の `pip install` 以降の4行を再実行してください。

### Mac Terminal

> **当該開発者は Windows・macOS での環境構築および動作を検証していません。以下は参考手順です。動作は保証しません。導入・実行は利用者ご自身の責任で行ってください。**

[macOS 版 Git](https://git-scm.com/downloads/mac) と [macOS 版 Python 3.12](https://docs.python.org/ja/3.12/using/mac.html) を用意します。ターミナルで `uname -m` を確認し、Apple Silicon（`arm64`）または Intel（`x86_64`）に合う Python を使います。macOS 標準の Python は置き換えません。Git が未導入の場合は `xcode-select --install` で Command Line Tools を導入できます。

ターミナルで1行ずつ実行します。ホームに同名のフォルダーがある場合は別の名前を使い、以後のパスも合わせます。

```bash
git --version
python3.12 --version
cd "$HOME"
git clone --branch develop --single-branch https://github.com/lanhu1971/UbuntuHome.git scm-optimization
cd scm-optimization
git status -sb
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m unittest discover -s tests -p 'test_web*.py'
python -m src.web
```

- `python3.12` が見つからない場合はターミナルを開き直し、`python3 --version` が 3.12 系なら `python3` で代用できます。Ubuntu 用の `sudo apt` は使いません。
- `pip check` とテストが成功し、起動 URL が表示されたら [日本語画面](http://127.0.0.1:8765/#ja) を開き、[手順5](#5-ブラウザで3画面を確認する) に進みます。HTTP 応答確認、停止・再起動、更新には手順4の `curl` と手順6・7を使えます。

**両 OS 共通の注意**　別の OS から `.venv` をコピーせず、利用する PC で作成してください。`No matching distribution found` が出た場合は、エラーに出たパッケージ、Python のバージョン、OS と CPU の組み合わせを確認してください。[OR-Tools の配布ファイル](https://pypi.org/project/ortools/9.15.6755/#files) を含む全依存関係の導入に成功するまでは、起動手順に進まないでください。ポートが使用中の場合は起動コマンドの末尾に `--port 18765` を追加し、[代替 URL](http://127.0.0.1:18765/#ja) から画面上のタブで移動します。

[開発経緯とデモの解説](scm-development-story.md#日本語) ・ [README](../README.md) ・ [English](#english)

---

## English

### SCM Console · First-time setup

Get the development version from the [public repository](https://github.com/lanhu1971/UbuntuHome/tree/develop) and try delivery planning, facility location and two-echelon planning on your computer. **GitHub defaults to `main`. Select `develop` for the current Web UI.**

The bundled demo uses synthetic data and local diagrams. You can finish all checks without signing in to GitHub, setting up PostgreSQL or PostGIS, running SQL, creating a `.env` file or obtaining Google API keys. Leave external maps off.

> **The developer has not tested installation or operation on Windows or macOS. These instructions are for reference only. Operation is not guaranteed. Install and run the software at your own risk.**

For Ubuntu start at step 1. For [Windows](#windows-setup) or [Mac](#mac-setup), start with the corresponding instructions, then continue to step 5 after the server starts.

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

The two initial delivery plans take about 20 seconds to calculate. **Wait for the terminal to print `http://127.0.0.1:8765/`**, then open [SCM Console in English](http://127.0.0.1:8765/#en). Keep the terminal open while using the application. This URL works on the computer running the server. For another computer, see [LAN access](#lan-access).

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

**Verification scope**　On December 15, 2026, we cloned `develop` at `fc35a43` on Ubuntu 24.04.4 LTS with Python 3.12.3 and Chrome. We verified environment creation, dependency installation, Web tests, HTTP 200, all three screens and recalculation. We used port 18765 to avoid an existing server. OS packages were already installed. The developer has not tested Windows or macOS.

### LAN access

For access from another computer on the same LAN, install the software on the server only. The client needs a browser. **HTTP access is unauthenticated. Devices in the allowed subnet can view and recalculate plans. Use synthetic data on a trusted LAN and keep confidential information and API keys out of the interface.**

1. Run `ip -br -4 addr` on the Ubuntu server to find the IPv4 address and prefix of the active Wi-Fi or Ethernet interface. The example below uses `192.168.1.20/24`.
2. Activate the virtual environment in the project root and run `python -m src.web --lan 192.168.1.20/24`, substituting the actual address and prefix. To keep the local instance running, start the LAN instance in a second terminal. Each has its own plan history.
3. After startup, open `http://192.168.1.20:8765/#en` on the other PC using the server IP without `/24`. Each computer’s `127.0.0.1` refers to itself. Navigate using the tabs. The LAN server does not distribute its Google Maps browser key.
4. If the page fails to load, check for an IP change, subnet mismatch, guest Wi-Fi client isolation or a firewall blocking TCP 8765. Press Ctrl+C in the LAN server terminal to stop sharing.

### Windows setup

> **The developer has not tested installation or operation on Windows or macOS. These instructions are for reference only. Operation is not guaranteed. Install and run the software at your own risk.**

Install [Git for Windows](https://git-scm.com/downloads/win) and [Python 3.12 for Windows](https://docs.python.org/3.12/using/windows.html) with the Python launcher and a 64-bit interpreter. This example assumes x64 Windows. Open PowerShell and run one line at a time. If your home directory already contains `scm-optimization`, use another folder name and adjust subsequent paths.

```powershell
git --version
py -3.12 --version
Set-Location -Path $HOME
git clone --branch develop --single-branch https://github.com/lanhu1971/UbuntuHome.git scm-optimization
Set-Location -Path .\scm-optimization
git status -sb
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_web*.py'
.\.venv\Scripts\python.exe -m src.web
```

- If `py` is missing, check the launcher installation and reopen PowerShell. If `python --version` reports 3.12.x, you can replace `py -3.12` with `python`.
- The commands run the [virtual environment’s Python](https://docs.python.org/3.12/library/venv.html) directly. You can skip `Activate.ps1` and leave the PowerShell execution policy unchanged. Skip the Ubuntu commands `sudo apt` and `source`.
- Once `pip check` and the tests pass and the startup URL appears, open the [English interface](http://127.0.0.1:8765/#en) and continue to [step 5](#5-check-the-three-screens-in-a-browser). For the HTTP check, run `(Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8765/').StatusCode` in a second PowerShell window and look for `200`.

Stop with **Ctrl+C**. Use these two commands to restart.

```powershell
Set-Location -Path "$HOME\scm-optimization"
.\.venv\Scripts\python.exe -m src.web
```

To update, stop the server and check `git status -sb` in the project folder. On a clean `develop` branch with no local commits, run `git pull --ff-only origin develop`. Repeat the last four lines of the initial setup starting with `pip install`.

### Mac setup

> **The developer has not tested installation or operation on Windows or macOS. These instructions are for reference only. Operation is not guaranteed. Install and run the software at your own risk.**

Install [Git for macOS](https://git-scm.com/downloads/mac) and [Python 3.12 for macOS](https://docs.python.org/3.12/using/mac.html). In Terminal, check `uname -m` and use a Python build matching Apple Silicon (`arm64`) or Intel (`x86_64`). Leave the system Python in place. If Git is missing, you can install Command Line Tools with `xcode-select --install`.

Run one line at a time in Terminal. If the target folder already exists in your home directory, choose another name and adjust the paths throughout.

```bash
git --version
python3.12 --version
cd "$HOME"
git clone --branch develop --single-branch https://github.com/lanhu1971/UbuntuHome.git scm-optimization
cd scm-optimization
git status -sb
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m unittest discover -s tests -p 'test_web*.py'
python -m src.web
```

- If `python3.12` is missing, reopen Terminal. If `python3 --version` reports 3.12.x, you can substitute `python3`. Skip the Ubuntu `sudo apt` commands.
- Once `pip check` and the tests pass and the startup URL appears, open the [English interface](http://127.0.0.1:8765/#en) and continue to [step 5](#5-check-the-three-screens-in-a-browser). For the HTTP check, shutdown, restart and updates, use the `curl` command in step 4 and the instructions in steps 6 and 7.

**For both operating systems**　Create `.venv` locally instead of copying it from another OS. If you see `No matching distribution found`, check the named package, Python version, OS and CPU architecture. Start the server only after all dependencies, including the appropriate [OR-Tools distribution](https://pypi.org/project/ortools/9.15.6755/#files), install successfully. If the port is busy, append `--port 18765` to the launch command, open the [alternate URL](http://127.0.0.1:18765/#en) and navigate using the tabs.

[Development story and demo results](scm-development-story.md#english) · [README](../README.en.md) · [日本語](#日本語)
