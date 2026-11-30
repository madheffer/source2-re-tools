// cdp.mjs <url> <script.js> [outfile]: run headless Edge (own profile), open url, evaluate the script (an async
// function body, may `return` JSON-able data), write the result as JSON to outfile or stdout.
import { spawn } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import http from 'node:http'
const [url, scriptFile, out] = process.argv.slice(2)
const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1'))
const port = 9342
const edge = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', ['--headless=new', `--remote-debugging-port=${port}`,
  `--user-data-dir=${path.join(here, '..', 'edge-profile2')}`, '--no-first-run', '--use-angle=d3d11', '--enable-unsafe-swiftshader=false', 'about:blank'], { stdio: 'ignore' })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
let ws
// the page saves large results with: await fetch('http://127.0.0.1:9440/save?name=x', { method: 'POST', mode: 'no-cors', body })
const saver = http.createServer((q, s) => { const name = new URL(q.url, 'http://x').searchParams.get('name'); const ch = []; q.on('data', (c) => ch.push(c)); q.on('end', () => { fs.writeFileSync(path.join(out ?? '.', name), Buffer.concat(ch)); s.end('ok') }) }).listen(9441)
try {
  let tabs
  for (let i = 0; i < 50; i++) { try { tabs = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break } catch { await sleep(200) } }
  const tab = tabs.find((t) => t.type === 'page')
  ws = new WebSocket(tab.webSocketDebuggerUrl)
  await new Promise((r) => ws.addEventListener('open', r))
  let id = 0; const pending = new Map()
  ws.addEventListener('message', (e) => {
    const m = JSON.parse(e.data)
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id) }
    if (m.method === 'Runtime.consoleAPICalled') console.error('[console]', m.params.args.map((a) => a.value ?? a.description).join(' '))
    if (m.method === 'Runtime.exceptionThrown') console.error('[exception]', m.params.exceptionDetails.exception?.description)
  })
  const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })) })
  await send('Runtime.enable'); await send('Page.enable'); await send('Network.enable'); await send('Network.setCacheDisabled', { cacheDisabled: true })
  await send('Page.navigate', { url })
  await sleep(4000)
  const body = fs.readFileSync(scriptFile, 'utf8')
  const r = await send('Runtime.evaluate', { expression: `(async () => { ${body} })().then((v) => JSON.stringify(v))`, awaitPromise: true, timeout: 3600000 })
  if (r.result?.exceptionDetails) { console.error('ERROR', r.result.exceptionDetails.exception?.description ?? JSON.stringify(r.result.exceptionDetails)); process.exitCode = 1 }
  else console.log(r.result.result.value)
  process.exit(process.exitCode ?? 0)
} finally { try { ws?.close() } catch {} edge.kill(); saver.close() }
