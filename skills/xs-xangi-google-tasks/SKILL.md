---
name: xs-xangi-google-tasks
description: Even Realities G2用Google Tasksアプリとxangi-google-tasks拡張をManaged Extensionとして導入・運用し、EHPKのbuildや稼働・認証確認を行う。「xangi-google-tasksをセットアップして」「G2のGoogle Tasksを確認して」「Google TasksのEHPKをbuildして」で使用。
---

# xangi-google-tasks

Even Realities G2 向け Google Tasks アプリ（`g2/`）と、接続先となる xangi Managed Extension（`server/`）をセットアップ・運用する。

`[SKILL_DIR]` はこの `SKILL.md` のディレクトリ、`[REPOSITORY]` は `[SKILL_DIR]/../..` を解決したリポジトリルートを表す。

## 実行フロー

### Step 1: 依頼範囲を固定する

次の操作を分けて扱う。

- Extension の導入・更新・起動・稼働確認
- G2 アプリ（`.ehpk`）の build・テスト
- `gog` の認証切れや疎通不良のトラブルシュート

build だけの依頼では Extension の再起動や外部配布を行わない。Extension 更新の許可はワークスペース側スキル変更の許可を兼ねない。

### Step 2: 現在状態を確認する

```bash
cd [REPOSITORY]
git status --short
xangi extension status xangi-google-tasks
xangi extension doctor xangi-google-tasks
```

未登録なら Step 3 へ進む。登録済みなら `doctor` の health で `ready: true` および `deviceTokenConfigured` / `gogFound` / `gogKeyringConfigured` / `sttConfigured` を確認する。

### Step 3: Managed Extension をセットアップする

1. `server/.env` を作成して権限を 600 にする。

```bash
cd [REPOSITORY]
cp server/.env.example server/.env
chmod 600 server/.env
```

2. `server/.env` に以下を設定する。
   - `GTASKS_DEVICE_TOKEN`: G2 アプリ用の Bearer トークン（`python3 -c "import secrets;print(secrets.token_urlsafe(32))"` で生成）
   - `GOG_ACCOUNT`, `GOG_KEYRING_PASSWORD`: `gog` の対象アカウントと file キーリングのパスワード
   - `GOG_BIN`: `gog` が PATH にない場合の絶対パス
   - `GROQ_API_KEY`: 音声追加を使う場合の Groq API キー

3. Extension を登録・起動し、`doctor` と疎通を確認する。

```bash
cd [REPOSITORY]
xangi extension link ./xangi-extension.json
xangi extension start xangi-google-tasks
xangi extension doctor xangi-google-tasks
```

疎通確認（xangi の device ingress 経由）:

```bash
curl -H "Authorization: Bearer $GTASKS_DEVICE_TOKEN" \
  http://<host>:18888/api/devices/xangi-google-tasks/lists
```

`server/.env` を変更した場合は `xangi extension restart xangi-google-tasks` で反映し、再度 `doctor` を確認する。

### Step 4: G2 アプリ（`.ehpk`）を build する

テストと通常ビルド:

```bash
cd [REPOSITORY]/g2
npm ci
npm test
npm run build
```

接続先 URL とトークンを初期値として埋め込んだ `.ehpk` を作る場合:

```bash
cd [REPOSITORY]/g2
BRIDGE_URL=http://<host>:18888/api/devices/xangi-google-tasks \
BRIDGE_TOKEN=<token> \
npm run pack:configured -- --output ./google-tasks-g2.ehpk
```

ダッシュボード用ウィジェットを使う場合は HTTPS の取得先 URL（例: Tailscale Serve）を `WIDGET_URL` で渡す。

```bash
WIDGET_URL=https://<host>.<tailnet>.ts.net:<port>/widget \
BRIDGE_URL=http://<host>:18888/api/devices/xangi-google-tasks \
BRIDGE_TOKEN=<token> \
npm run pack:configured -- --output ./google-tasks-g2.ehpk
```

生成した設定埋め込み `.ehpk` にはトークンが含まれるため、外部共有や git コミットをしない。

### Step 5: 更新する

リポジトリ管理 Extension の更新時は `xangi-extension.json` の `update.prepare`（`./scripts/prepare-update`）が実行権限の確認と `server/runtime.py` の構文検査を行う。

更新後は同梱の `skills/xs-xangi-google-tasks/SKILL.md` とワークスペース側の同名スキルを比較し、運用手順に実質差分がある場合だけ更新を提案する。

## Gotchas / よくある失敗

- **`gog` が `invalid_grant` で失敗する**: Google Cloud の OAuth 同意画面が「テスト中」のままだとリフレッシュトークンが 7 日で失効する。[XANGI_SETUP.md](../../XANGI_SETUP.md) の手順で公開ステータスを「本番環境」へ切り替え、`gog auth add ... --force-consent` で再ログインする。
- **ウィジェットが表示されない**: Even アプリ 2.5.0 以上が必要。またトークンはアプリ起動時に Even アプリのストレージ（`gtasksWidgetToken`）へ書き込まれるため、インストール後に一度アプリを開いてからダッシュボードへ追加する。
- **秘密情報の露出**: `server/.env`、`GTASKS_DEVICE_TOKEN`、`GOG_KEYRING_PASSWORD`、`GROQ_API_KEY`、設定埋め込み `.ehpk` をチャット出力やコミットに含めない。
- **サーバーの単体テスト**: サーバー側を変更したら `cd [REPOSITORY]/server && python3 -m unittest -v` と `[REPOSITORY]/scripts/prepare-update` を実行する。
