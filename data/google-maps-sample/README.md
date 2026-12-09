# Google マップのサンプル配送ルート保存記録

日本語 · [English](README.en.md)

- 保存日は 2026-12-07（日本時間）です。
- 保存先は `/home/lanhu/workspace/scm-optimization/data/google-maps-sample/` です。
- 経路は **拠点 → 顧客 A → 顧客 B → 拠点** です。開発用の合成シナリオの座標を使用しました。
- 保存時に Google マップが表示した自動車経路は **17.3 km、37分** でした。阪神高速12号守口線を経由し、有料区間が含まれます。距離と所要時間は再検索時に変わる場合があります。

| 保存ファイル | 内容 |
| --- | --- |
| [route.png](route.png) | Google マップの経路画面。道路に沿った経路、距離・所要時間、地図の帰属表示を含みます。インターネット接続なしで閲覧できます。 |
| [route.html](route.html) | 同じ訪問順を Google マップで再表示するリンクです。 |
| [route.url](route.url) | 同じ経路 URL のショートカットです。 |
| [README.md](README.md) | この保存記録です。 |

Ubuntu のデスクトップで PNG を開くには `xdg-open /home/lanhu/workspace/scm-optimization/data/google-maps-sample/route.png` を実行します。
