# セットアップ（xangi 向け）

## 前提

- xangi の device ingress が有効で、G2 を使うスマホから xangi の Web ポート（既定 18888）に Tailscale で届くこと
- `gog` が Tasks の権限付きで認証済みであること（`gog auth list` の services に `tasks`）
- 音声追加を使う場合は Groq の API キー
- 動作確認した xangi: 2026-11-27 時点の `local/patches`（device ingress 対応版）

## 1. サーバー設定

```sh
cp server/.env.example server/.env
chmod 600 server/.env
```

`server/.env` に次を設定します。

- `GTASKS_DEVICE_TOKEN`: G2 アプリ用の Bearer。`python3 -c "import secrets;print(secrets.token_urlsafe(32))"` で生成
- `GOG_ACCOUNT`, `GOG_KEYRING_PASSWORD`: gog の対象アカウントと file キーリングのパスワード
- `GOG_BIN`: gog が PATH にない場合のパス
- `GROQ_API_KEY`: 音声追加用

## 2. 拡張の登録と起動

```sh
xangi extension link ./xangi-extension.json
xangi extension start xangi-google-tasks
xangi extension doctor xangi-google-tasks
```

`doctor` の health で `ready: true`、`deviceTokenConfigured` / `gogFound` / `gogKeyringConfigured` / `sttConfigured` が true であることを確認します。

疎通確認:

```sh
curl -H "Authorization: Bearer $GTASKS_DEVICE_TOKEN" \
  http://<host>:18888/api/devices/xangi-google-tasks/lists
```

## 3. G2 アプリ（EHPK）

```sh
cd g2
npm ci
BRIDGE_URL=http://<host>:18888/api/devices/xangi-google-tasks BRIDGE_TOKEN=<token> \
  npm run pack:configured -- --output ./google-tasks-g2.ehpk
```

ダッシュボード用ウィジェットを使う場合は、取得先の HTTPS URL も渡します。Even Hub の CLI（0.3.1 以降）はウィジェットの取得先に HTTPS を求めます。Tailscale Serve で tailnet 内だけに公開する例:

```sh
tailscale serve --bg --https=<port> --set-path / http://127.0.0.1:18888/api/devices/xangi-google-tasks
WIDGET_URL=https://<host>.<tailnet>.ts.net:<port>/widget npm run pack:configured -- ...
```

ウィジェットは Even アプリ 2.5.0 以上が必要です（`min_sdk_version` 0.0.16）。token はアプリ起動時と設定保存時に Even アプリのストレージ（`gtasksWidgetToken`）へ書き込まれるので、インストール後に一度アプリを開いてからダッシュボードに追加してください。

`app.json` の `package_id` は Even Hub 上で一意にする必要があります。EHPK には token が埋め込まれるため、他人に渡さないでください。

スマホの Even アプリでこのアプリを開くと、接続先 URL と token を変更できます。保存した値は EHPK の埋め込み値より優先されます。

## 4. 操作スキルの導入

xangi からこの拡張のセットアップ・稼働確認・EHPK ビルドを依頼したい場合は、同梱の [skills/xs-xangi-google-tasks/SKILL.md](skills/xs-xangi-google-tasks/SKILL.md) を、会話が使うワークスペースの `skills/xs-xangi-google-tasks/SKILL.md` へコピーしてください。同名スキルが既にある場合は、上書き前に内容を比較します。

## データと保存先

- タスクのデータは Google Tasks にだけあり、この拡張は保存しません
- 設定は `server/.env`（このリポジトリ内、git 管理外）
- 削除したタスクは Google Tasks のゴミ箱に入らず、元に戻せません

## gog の認証が 7 日で切れる問題と永続化

### 原因

Google Cloud の OAuth 同意画面（Google Auth Platform →「対象」）の公開ステータスが **「テスト中（Testing）」** のままだと、発行されたリフレッシュトークンは **7 日間で自動的に失効**します。

失効すると `gog` の呼び出しが次のエラーで失敗し、Google Tasks の閲覧・操作ができなくなります（Calendar や Gmail など `gog` の他サービスも同様に失敗します）。

```text
oauth2: "invalid_grant" "Token has been expired or revoked."
```

### 永続化手順

OAuth アプリの公開ステータスを **「本番環境（In production）」** に切り替え、その後に `gog` を再ログインします。

1. **ブランディングの必須項目を設定する**
   - Google Cloud Console の「Google Auth Platform」→「ブランディング」を開く。
   - アプリ名・ユーザーサポートメール・デベロッパー連絡先メールに加え、**ホームページ URL**・**プライバシーポリシー URL**・**承認済みドメイン**を入力して保存する（これらが空欄だと「アプリを公開」ボタンが押せない）。
   - 公開サイトがない場合は、GitHub Pages などに簡単な案内ページとプライバシーポリシーを置き、その URL とドメイン（例: `<user>.github.io`、小文字で一致させる）を指定できる。
2. **公開ステータスを「本番環境」へ切り替える**
   - 「対象（Audience）」ページで「アプリを公開」を押し、公開ステータスを「本番環境」にする。
   - 自分だけで使う場合（上限 100 ユーザー以内）は、Google の審査（Verification）を完了しなくても切り替えられる。初回ログイン時に未確認アプリの警告画面が出るため、「詳細」→「（アプリ名）に移動」で続行する。
3. **本番環境化後に `gog` を再ログインする（必須）**
   - テスト中に発行済みのトークンは本番化しても 7 日で切れるため、切り替え後に `--force-consent` を付けて新しいリフレッシュトークンを取得し直す。

```sh
gog auth add <your-account@gmail.com> --services tasks --remote --step 1 --force-consent
# 表示された認証 URL をブラウザで開いて承認し、リダイレクト先 URL を使って --step 2 を実行する
```

他のサービスも併用している場合は `--services gmail,drive,calendar,tasks` のようにまとめて指定する。

4. **更新を確認する**
   - `gog auth list` でトークンの作成日時が本番環境化後の時刻に更新されたことと、`gog tasks lists list` が成功することを確認する。
