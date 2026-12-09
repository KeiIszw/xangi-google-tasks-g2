日本語 | [English](README.en.md)

# xangi-google-tasks-g2

Even Realities G2 で Google Tasks を閲覧・操作するためのアプリと、その接続先になる [xangi](https://github.com/karaage0703/xangi) Managed Extension です。サーバー側は Python 標準ライブラリだけで動きます。

## 動作画面

| タスクリスト一覧 | タスク一覧 |
| --- | --- |
| ![タスクリスト一覧](docs/screenshots/lists.png) | ![タスク一覧](docs/screenshots/tasks.png) |

| タスク操作メニュー | 期日変更 |
| --- | --- |
| ![タスク操作メニュー](docs/screenshots/action-menu.png) | ![期日変更](docs/screenshots/due-picker.png) |

| ダッシュボード用ウィジェット（expanded） |
| --- |
| ![ダッシュボード用ウィジェット](docs/screenshots/widget.png) |

※ EvenHub Simulator 上でサンプルデータを使って撮影した画面です（ウィジェットは `public/widget/layout.json` とサーバー出力をシミュレータ上で再現した表示です）。

## 主な機能

- タスクリストの一覧とタスク一覧の閲覧（期日、期限切れの `!`、子タスクの字下げを表示）
- タスクの完了／未完了の切り替え
- 期日の変更（期日なし、今日〜30日後）。期日は日付だけを扱います（Google Tasks API が時刻を保持しないため）
- タスクの削除（確認画面あり）
- リングの長押し中に話してタスクを追加（指を離すと確認画面）
- 完了済み（直近30日）の表示切り替え
- ダッシュボード用ウィジェット: 全リストの未完了タスクを G2 アプリの一覧と同じ順で表示し、件数と期限切れ・今日の数を見出しに出します（5分ごとに更新）

タイトルやメモの編集は Google Tasks の公式アプリで行う想定です。

## セットアップ

Python 3、device ingress 対応の xangi、Tasks 権限付きで認証済みの `gog` CLI、Even Realities G2 が必要です（音声追加を使う場合は Groq API キーも必要）。リポジトリを取得し、`server/.env` を設定したうえで登録・起動します。

```bash
cp server/.env.example server/.env
chmod 600 server/.env
xangi extension link ./xangi-extension.json
xangi extension start xangi-google-tasks
xangi extension doctor xangi-google-tasks
```

環境変数の設定、G2 アプリ（`.ehpk`）のビルド、ウィジェット用 HTTPS 公開、`gog` トークンの永続化手順は [XANGI_SETUP.md](XANGI_SETUP.md) を参照してください。

## 使い方

### G2 での操作

- **上下スクロール**: 選択
- **タップ**: 開く／決定
- **ダブルタップ**: 戻る（リスト一覧ではアプリ終了）
- **長押し（タスク一覧で）**: 音声でタスクを追加

### AI エージェントからの運用

xangi からこの拡張のセットアップ・稼働確認・EHPK ビルドを依頼したい場合は、同梱の [`xs-xangi-google-tasks` スキル](skills/xs-xangi-google-tasks/SKILL.md) をワークスペースの `skills/xs-xangi-google-tasks/SKILL.md` へ追加してください。

## 構成

```text
G2 アプリ (g2/) ──HTTP──> xangi :18888 /api/devices/xangi-google-tasks/*
                               └─> server/runtime.py /device/*
                                      ├─ gog CLI ──> Google Tasks API
                                      └─ Groq Whisper（音声追加の文字起こし）
```

ウィジェットのデータは Even アプリ本体が HTTPS で取得し、Authorization ヘッダーを付けられないため、`/widget` に限り device token をクエリ `token` で受け付けます。

Google の OAuth トークンは xangi を動かすマシンの `gog` キーリングに置いたままにし、G2 やスマホには渡しません。なお、Google Cloud の OAuth 同意画面が「テスト中」のままだとトークンが 7 日で失効するため、継続運用する場合は本番環境へ切り替えて再ログインしてください。

## 開発

```bash
cd server && python3 -m unittest -v        # サーバーの単体テスト
cd g2 && npm ci && npm test && npm run build
```

`evenhub-simulator --automation-port 9898 http://localhost:5173` で、上下・タップ・ダブルタップの操作と画面キャプチャを自動化できます（長押しは未対応）。

## ドキュメント

- [セットアップガイド](XANGI_SETUP.md) - サーバー設定、EHPK ビルド、スキル導入、`gog` トークン永続化の手順
- [同梱スキル (`xs-xangi-google-tasks`)](skills/xs-xangi-google-tasks/SKILL.md) - AI エージェント向けの導入・運用手順
- [ランタイム実装 (`server/runtime.py`)](server/runtime.py) - device ingress 経由のエンドポイント一覧

## License

[MIT](LICENSE)
