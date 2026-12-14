# MD File一覧

日本語 · [English](markdown-files.en.md)

| ファイル | 現在の役割 |
| --- | --- |
| [README.md](../README.md) | 概要・環境構築・使い方 |
| [AGENTS.md](../AGENTS.md) | Codex 向け開発指示 |
| [CLAUDE.md](../CLAUDE.md) | Claude Code 向け開発指示 |
| [SKILL.md](../SKILL.md) | SCM の調査・実装・検証手順 |
| [ROADMAP.md](../ROADMAP.md) | 段階別の開発計画と進捗 |
| [CHANGELOG.md](../CHANGELOG.md) | リリースごとの変更点 |
| [docs/design.md](design.md) | 設計・数理モデル・テスト仕様 |
| [docs/development-log.md](development-log.md) | 開発と検証の記録 |
| [docs/facility-location-guide.md](facility-location-guide.md) | 拠点配置の実行手順 |
| [data/google-maps-sample/README.md](../data/google-maps-sample/README.md) | Google マップ用サンプルの説明 |
| [docs/markdown-files.md](markdown-files.md) | この一覧と整理案 |

## AI 向け開発文書の整理案

**検討中の案です。** 現行の開発指示と承認手順は変更していません。

AGENTS.md、CLAUDE.md、SKILL.md には、DB 操作、API 課金、認証情報、Git 操作、段階開発、日英文書の更新に関する指示が重複しています。特に CLAUDE.md と SKILL.md の「段階開発」は同じ文章です。

`main` では、3つの指示書すべてがコミットと push の前に承認を求めています。`develop` の AGENTS.md にある通常開発の包括承認は、`main` には適用されません。

| 整理先の案 | 記載する内容 |
| --- | --- |
| `docs/development-rules.md`（新設案） | Git 運用と承認、DB 操作制限、API 課金対策、認証情報管理、開発工程、テスト方針、日英文書の更新、リリース手順 |
| AGENTS.md と CLAUDE.md | 共通ルールと SKILL.md への参照、および各ツール固有の指示 |
| SKILL.md | PostgreSQL・PostGIS の調査、Google Routes の行列と単位、OR-Tools による CVRP・VRPTW・拠点配置の実装と検証手順 |
