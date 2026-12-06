// 接続先を埋め込んだ EHPK を作るスクリプト。
//
// 使い方:
//   BRIDGE_URL=http://<host>:18888/api/devices/xangi-google-tasks BRIDGE_TOKEN=... \
//   WIDGET_URL=https://<host>.<tailnet>.ts.net:<port>/widget \
//     npm run pack:configured -- --output ./google-tasks-g2.ehpk
//
// WIDGET_URL はダッシュボード用ウィジェットの取得先。Even アプリ本体が取得し、
// evenhub-cli 0.3.1 以降は HTTPS 以外を受け付けないため、BRIDGE_URL とは別に指定する
// （Tailscale Serve で tailnet 内だけに HTTPS を出す想定）。省略するとウィジェットは
// manifest の仮 URL のままで、データを取得できない。
//
// 処理:
//   1. app.json の network whitelist に BRIDGE_URL の origin を足した一時 manifest を作る
//      （Even アプリは whitelist 外への通信を許可しないため）。
//   2. VITE_BRIDGE_URL / VITE_BRIDGE_TOKEN を初期値として埋め込んで build する。
//   3. evenhub pack で .ehpk を出力する。
// 生成物には token が含まれるため、他人に渡さないこと。
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { spawnSync } from 'node:child_process'
import appManifest from '../app.json' with { type: 'json' }
import sdkPackage from '../node_modules/@evenrealities/even_hub_sdk/package.json' with { type: 'json' }

function argValue(name, fallback) {
  const args = process.argv.slice(2)
  const inline = args.find(arg => arg.startsWith(`${name}=`))
  if (inline) return inline.slice(name.length + 1)
  const index = args.indexOf(name)
  return index >= 0 && args[index + 1] ? args[index + 1] : fallback
}

function run(command, args, env = process.env) {
  const result = spawnSync(command, args, { stdio: 'inherit', env })
  if (result.status !== 0) process.exit(result.status ?? 1)
}

const bridgeUrl = argValue('--bridge-url', process.env.BRIDGE_URL)
const bridgeToken = argValue('--bridge-token', process.env.BRIDGE_TOKEN || '')
const widgetUrl = argValue('--widget-url', process.env.WIDGET_URL || '')
const output = resolve(argValue('--output', './google-tasks-g2.ehpk'))
if (!bridgeUrl) {
  console.error('BRIDGE_URL or --bridge-url is required')
  process.exit(1)
}
const origin = new URL(bridgeUrl).origin
if (widgetUrl && new URL(widgetUrl).protocol !== 'https:') {
  console.error('WIDGET_URL must be https://')
  process.exit(1)
}
const origins = [origin, ...(widgetUrl ? [new URL(widgetUrl).origin] : [])]

const manifest = structuredClone(appManifest)
for (const permission of manifest.permissions ?? []) {
  if (permission.name !== 'network') continue
  permission.whitelist = Array.from(new Set([...(permission.whitelist ?? []), ...origins]))
}
const manifestPath = join(mkdtempSync(join(tmpdir(), 'gtasks-g2-pack-')), 'app.configured.json')
writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`)

run('npm', ['run', 'build'], { ...process.env, VITE_BRIDGE_URL: bridgeUrl, VITE_BRIDGE_TOKEN: bridgeToken })

// ビルド後の dist/widget/manifest.json の取得先を差し替える。互換形式のため
// data.endpoint と data.request.url を同じ値にそろえる（hub.evenrealities.com/docs/build/widgets）。
if (widgetUrl) {
  const widgetManifestPath = './dist/widget/manifest.json'
  const widgetManifest = JSON.parse(readFileSync(widgetManifestPath, 'utf8'))
  widgetManifest.data.endpoint = widgetUrl
  widgetManifest.data.request.url = widgetUrl
  writeFileSync(widgetManifestPath, `${JSON.stringify(widgetManifest, null, 2)}\n`)
}
// --sdk-ver を渡さないと evenhub pack は npm 最新の SDK を前提に min_app_version を
// 引き上げる。実際に組み込んだ SDK の版を渡して、app.json の値と食い違わないようにする。
run('npx', ['evenhub', 'pack', manifestPath, './dist', '--sdk-ver', sdkPackage.version, '--output', output])
console.log(`manifest: ${manifestPath}`)
