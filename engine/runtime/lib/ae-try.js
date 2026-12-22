// ae-try: a plugin's tools and skills as a task session would have them, without a session.
//
//   ae-try <plugin>                             what it gives a session: the tools its index.js registers, the tools
//                                               of the MCP servers its rows connect (named as a session sees them,
//                                               mcp__<server>__<tool>), with descriptions and parameters; and its
//                                               skills: the ones dsh loads, and the ones it would skip without a
//                                               word, with the reason
//   ae-try <plugin> <tool> ['<json arguments>'] call one, with the plugin's default configuration (cordis.patch.yml)
//   ae-try --mcp <url> [<tool> ['<json>']]      list or call the tools of an MCP server (streamable HTTP)
//   options: --timeout <seconds> (default 120)
//
// <plugin> is a plugin's name (pubmed) or directory. A session tool runs in this process with a
// stand-in for dsh's plugin context: `tools` and the plugin's configuration, nothing else. It prints what the model
// would get (the tool's rendered result) or the error it would get (invalid arguments too); exit 1 on an error.
// An MCP server is reached by the name the plugin's row gives it: the cluster's service of that name, or your own
// test deployment of it (`ae-deploy`), which takes the name over in your box.
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { register } = require('node:module')

const DSH = process.env.AE_DSH_ROOT || '/usr/local/lib/node_modules/@deepseek-ai/dsh'
const PLUGINS = process.env.AE_PLUGINS_ROOT || '/plugins'
const MCP_CLIENT = '@deepseek-ai/dsh-mcp-client'
const USAGE = 'usage: ae-try <plugin> [<tool> [\'<json arguments>\']] | ae-try --mcp <url> [<tool> [\'<json>\']]   (--timeout <seconds>)'

// a plugin imports dsh's packages (@deepseek-ai/dsh-tools, schemastery) as peers: resolved from dsh's own installation
register('data:text/javascript,' + encodeURIComponent(`
const DSH = ${JSON.stringify(pathToFileURL(path.join(DSH, 'package.json')).href)}
export async function resolve(specifier, context, next) {
  try { return await next(specifier, context) } catch (error) {
    if (specifier.startsWith('@deepseek-ai/')) return next(specifier, { ...context, parentURL: DSH })
    throw error
  }
}`))

function fail(message, code = 1) {
  process.stderr.write(`ae-try: ${message}\n`)
  process.exit(code)
}

function args() {
  const a = process.argv.slice(2)
  if (a[0] === '--help' || a[0] === '-h') { console.log(USAGE); process.exit(0) }
  let timeout = 120
  const i = a.indexOf('--timeout')
  if (i >= 0) { timeout = Number(a[i + 1]); a.splice(i, 2) }
  if (!(timeout > 0)) fail('--timeout takes seconds', 2)
  const mcp = a[0] === '--mcp'
  if (mcp) a.shift()
  if (!a.length) fail(USAGE, 2)
  let input = {}
  if (a[2] !== undefined) {
    try { input = JSON.parse(a[2]) } catch (e) { fail(`the arguments are not JSON: ${e.message}`, 2) }
  }
  return { mcp, target: a[0], tool: a[1], input, timeoutMs: timeout * 1000 }
}

function pluginDir(name) {
  const n = name.replace(/\/+$/, '')
  const rel = n.startsWith('bundle-') ? path.join('bundles', n.slice('bundle-'.length)) : n
  for (const d of [path.join(PLUGINS, rel), path.join(PLUGINS, 'bundles', rel), path.resolve(n)]) {
    if (fs.existsSync(path.join(d, 'package.json'))) return d
  }
  fail(`no plugin ${name} (a directory with a package.json: <name>, bundles/<name>)`, 2)
}

function rows(dir) {
  const f = path.join(dir, 'cordis.patch.yml')
  if (!fs.existsSync(f)) return []
  const YAML = require(path.join(DSH, 'node_modules', 'yaml'))
  const ops = YAML.parse(fs.readFileSync(f, 'utf8')) || []
  return (Array.isArray(ops) ? ops : []).flatMap((op) => (op && Array.isArray(op.insert) ? op.insert : []))
    .filter((r) => r && typeof r === 'object')
}

function text(blocks) {
  if (!Array.isArray(blocks)) return typeof blocks === 'string' ? blocks : JSON.stringify(blocks, null, 2)
  return blocks.map((b) => (b && b.type === 'text' ? b.text : JSON.stringify(b))).join('\n')
}

function show(name, description, parameters) {
  console.log(`  ${name}`)
  for (const line of String(description || '').split('\n')) console.log(`    ${line}`)
  console.log(`    parameters: ${JSON.stringify(parameters ?? {})}`)
}

// ---------------------------------------------------------------- MCP (streamable HTTP)
class Mcp {
  constructor(url, timeoutMs) { this.url = url; this.timeoutMs = timeoutMs; this.n = 0; this.session = undefined }

  async post(body) {
    const headers = { 'content-type': 'application/json', accept: 'application/json, text/event-stream' }
    if (this.session) headers['mcp-session-id'] = this.session
    const res = await fetch(this.url, { method: 'POST', headers, body: JSON.stringify(body), signal: AbortSignal.timeout(this.timeoutMs) })
    this.session = res.headers.get('mcp-session-id') || this.session
    const raw = await res.text()
    if (!res.ok) throw new Error(`${body.method}: HTTP ${res.status} ${raw.slice(0, 300)}`)
    return { raw, sse: (res.headers.get('content-type') || '').includes('text/event-stream') }
  }

  async request(method, params) {
    const id = ++this.n
    const { raw, sse } = await this.post({ jsonrpc: '2.0', id, method, params })
    const messages = sse
      ? raw.split('\n').filter((l) => l.startsWith('data:')).map((l) => { try { return JSON.parse(l.slice(5)) } catch { return undefined } })
      : [JSON.parse(raw)]
    const msg = messages.find((m) => m && m.id === id)
    if (!msg) throw new Error(`${method}: no answer in ${raw.slice(0, 300)}`)
    if (msg.error) throw new Error(`${method}: ${msg.error.message || JSON.stringify(msg.error)}`)
    return msg.result
  }

  async open() {
    await this.request('initialize', { protocolVersion: '2025-03-26', capabilities: {}, clientInfo: { name: 'ae-try', version: '1' } })
    await this.post({ jsonrpc: '2.0', method: 'notifications/initialized' })
    return this
  }

  async tools() { return (await this.request('tools/list', {})).tools || [] }

  async call(name, input) { return this.request('tools/call', { name, arguments: input }) }
}

async function mcpList(url, timeoutMs, prefix = '') {
  const tools = await (await new Mcp(url, timeoutMs).open()).tools()
  for (const t of tools) show(prefix + t.name, t.description, t.inputSchema)
  if (!tools.length) console.log('  (no tools)')
}

async function mcpCall(url, tool, input, timeoutMs) {
  const result = await (await new Mcp(url, timeoutMs).open()).call(tool, input)
  console.log(text(result.content))
  if (result.isError) process.exit(1)
}

// ---------------------------------------------------------------- skills, as dsh's own provider loads them
async function skills(dir) {
  const root = path.join(dir, 'skills')
  if (!fs.existsSync(root)) return undefined
  const warnings = []
  const ctx = { logger: { warn: (m) => warnings.push(String(m)), info() {}, debug() {}, error() {} }, get: () => undefined }
  const control = { invalidate() {}, signal: new AbortController().signal }
  const mod = await import(pathToFileURL(path.join(DSH, 'node_modules', '@deepseek-ai', 'dsh-skill-filesystem', 'lib', 'index.js')).href)
  const provider = new mod.FileSystemSkillProvider(ctx, control, { providerName: 'ae-try', includeDefaultRoots: false, customSkillDirs: [root] })
  let listed
  try {
    listed = await provider.list({})
  } finally {
    Promise.resolve(provider.dispose()).catch(() => {})
  }
  const loaded = (Array.isArray(listed) ? listed : listed.candidates).map((s) => ({ name: s.name, description: s.description, path: s.path }))
  const skipped = []
  for (const w of warnings) {
    const m = /^skill file (.+?) ignored: (.*)$/s.exec(w)
    if (m) skipped.push({ file: path.relative(dir, m[1]), why: m[2] })
  }
  for (const e of fs.readdirSync(root, { withFileTypes: true })) {
    if (!e.isDirectory() || e.name.startsWith('.')) continue
    const f = path.join(root, e.name, 'SKILL.md')
    if (!fs.existsSync(f)) skipped.push({ file: path.relative(dir, f), why: 'there is no SKILL.md in this directory' })
  }
  return { loaded, skipped }
}

async function showSkills(dir, pkg, target) {
  let res
  try {
    res = await skills(dir)
  } catch (e) {
    console.log(`skills of ${pkg.name}: could not be listed with dsh's skill provider (${e && e.message ? e.message : e}); check them with: ae-check ${target}`)
    return true
  }
  if (res === undefined) return false
  if (res.loaded.length) {
    console.log(`skills of ${pkg.name}, as a session's skill catalog will have them:`)
    for (const s of res.loaded) {
      console.log(`  ${s.name}`)
      console.log(`    ${s.description}`)
    }
  }
  if (res.skipped.length) {
    console.log(`skills of ${pkg.name} that NO session will load (dsh skips them without telling anyone):`)
    for (const s of res.skipped) console.log(`  ${s.file}: ${s.why}`)
    console.log('  write a skill with the write_skill tool: its header always loads')
  }
  return res.loaded.length + res.skipped.length > 0
}

// ---------------------------------------------------------------- a plugin's own index.js
async function sessionTools(dir, pkg, row) {
  const missing = new Set()
  const registered = []
  const target = {
    tools: { register(tool) { registered.push(tool); return () => {} } },
    on() { return () => {} },
    effect(fn) { try { fn() } catch {} return () => {} },
    plugin() { return { dispose() {} } },
    get() { return undefined },
    logger() { return { info() {}, warn() {}, error() {}, debug() {} } },
  }
  const ctx = new Proxy(target, {
    get(t, p) { if (typeof p === 'string' && !(p in t) && p !== 'then') missing.add(p); return t[p] },
  })
  const main = path.join(dir, pkg.main || 'index.js')
  if (!fs.existsSync(main)) return { registered, missing }
  const mod = await import(pathToFileURL(main).href)
  const apply = mod.apply || (mod.default && mod.default.apply) || (typeof mod.default === 'function' ? mod.default : undefined)
  if (!apply) throw new Error(`${main} exports no apply(ctx, config)`)
  const Config = mod.Config || (mod.default && mod.default.Config)
  const raw = (row && row.config) || {}
  await apply(ctx, typeof Config === 'function' ? Config(raw) : raw)
  return { registered, missing }
}

async function main() {
  const a = args()
  if (a.mcp) return a.tool ? mcpCall(a.target, a.tool, a.input, a.timeoutMs) : (console.log(`MCP server ${a.target}:`), mcpList(a.target, a.timeoutMs))

  const dir = pluginDir(a.target)
  const pkg = JSON.parse(fs.readFileSync(path.join(dir, 'package.json'), 'utf8'))
  const all = rows(dir)
  const own = all.find((r) => r.name === pkg.name)
  const servers = all.filter((r) => r.name === MCP_CLIENT && r.config && r.config.url)
  let local = { registered: [], missing: new Set() }
  if (own || !servers.length) {
    try {
      local = await sessionTools(dir, pkg, own)
    } catch (e) {
      fail(`loading ${pkg.name}'s index.js failed: ${e && e.stack ? e.stack : e}`)
    }
  }
  const note = () => local.missing.size && process.stderr.write(
    `ae-try: the plugin used what this stand-in for dsh's context does not have: ${[...local.missing].join(', ')}\n`)

  if (!a.tool) {
    if (local.registered.length) {
      console.log(`session tools of ${pkg.name} (index.js, config of row ${own ? own.id : '(none)'}):`)
      for (const t of local.registered) show(t.name, t.description, t.parameters)
    }
    for (const r of servers) {
      console.log(`MCP server \`${r.config.serverName}\` (row ${r.id}, ${r.config.url}), as a session sees its tools:`)
      try { await mcpList(r.config.url, a.timeoutMs, `mcp__${r.config.serverName}__`) } catch (e) { console.log(`  (not reachable: ${e.message}; a service you changed runs here after: ae-deploy ${a.target})`) }
    }
    const hasSkills = await showSkills(dir, pkg, a.target)
    if (!local.registered.length && !servers.length) console.log(`${pkg.name} gives a session no tools` + (hasSkills ? '' : ' and no skills (prompts or data only)'))
    note()
    return
  }

  const m = /^mcp__(.+?)__(.+)$/.exec(a.tool)
  const server = m && servers.find((r) => r.config.serverName === m[1])
  if (server) return mcpCall(server.config.url, m[2], a.input, a.timeoutMs)
  const tool = local.registered.find((t) => t.name === a.tool)
  if (!tool) fail(`${pkg.name} has no tool ${a.tool} (list them: ae-try ${a.target})`, 2)
  const exec = {
    callId: 'ae-try', rootCallId: 'ae-try', name: tool.name, arguments: a.input, agent: undefined, token: {},
    signal: AbortSignal.timeout(a.timeoutMs), deferContext() {}, concludeTurn() {},
  }
  let value
  try {
    value = await tool.execute(a.input, exec)
  } catch (e) {
    note()
    fail(`${tool.name}: ${e && e.message ? e.message : e}${e && e.violations ? ' ' + JSON.stringify(e.violations) : ''}`)
  }
  const rendered = tool.output && typeof tool.output.render === 'function' ? tool.output.render(a.input, value) : value
  console.log(text(rendered))
  note()
}

main().then(() => process.exit(0), (e) => fail(e && e.message ? e.message : String(e)))
