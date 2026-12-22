/**
 * medref: the reference service of med-e1 and the plugin every medref tool and source plugin needs.
 *
 * It provides the Cordis service `medref`:
 *
 *   registerSource({ id, sha256, size, file, env, fragment })
 *       a source plugin's data and code: an index pack (merged into the full-text index), or a lookup database
 *       handed to the service through the environment variable `env`; `fragment` is the source's Python part.
 *   registerFragment({ plugin, path })
 *       a tool plugin's Python part (the route of its tool).
 *   client
 *       the HTTP client the tools share: call(path, body, exec, timeoutMs), placeholderId(id), lastHits.
 *   url, status
 *       where the service answers once it is ready; 'starting', 'ready', 'failed' or 'external'.
 *
 * and runs the service.  When the registrations settle it gathers the packs (a pack beside its plugin, one
 * downloaded before into the data directory, or one it downloads now from the med-e1 dataset and checks against
 * its sha256), merges the index packs into one full-text index (kept per set of packs), and starts
 * `python3 server/server.py` on a free local port with the registered Python parts.  With MEDREF_URL set it runs
 * nothing and every tool uses that service.
 *
 * Environment: MEDREF_URL, MEDREF_PYTHON (default python3), MEDREF_DATA (default $DSH_HOME/med-e1, else
 * ~/.dsh/med-e1), HF_TOKEN (access to the dataset), MEDREF_DATASET (default med-e/med-e1), HF_ENDPOINT
 * (default https://huggingface.co); passed on to the service: NCBI_API_KEY, OPENFDA_API_KEY, MEDREF_RAW.
 */
import { createHash } from 'node:crypto'
import { appendFileSync, createReadStream, createWriteStream, existsSync, mkdirSync, readdirSync, realpathSync,
  renameSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { createServer } from 'node:net'
import { homedir } from 'node:os'
import { join } from 'node:path'
import { Readable } from 'node:stream'
import { pipeline } from 'node:stream/promises'
import { fileURLToPath } from 'node:url'
import { Service } from '@deepseek-ai/cordis'

export const name = 'medref'
export const inject = ['subprocess']

const HERE = fileURLToPath(new URL('.', import.meta.url))
const SETTLE_MS = 800            // registrations arrive one plugin at a time: wait for them to settle
const START_TIMEOUT_MS = 180000  // the service answers /health within this
const READY_WAIT_MS = 60000      // a tool call waits this long for a service that is still starting

// ------------------------------------------------------------------ the client the tools share
// The ids a model types when it has not read a search hit: the schema's own parameter name or a
// word from the description.  A get_reference with one of them would only return an error, so the
// client remembers the session's last search (search_medical_references keeps it in lastHits) and
// get_reference answers a placeholder with those real hit ids, so the next call can succeed.
const PLACEHOLDER_IDS = new Set(['id', 'doc_id', 'docid', 'document', 'document_id', 'hit', 'hit_id',
  'string', 'value', 'none', 'null', 'undefined', 'text', 'query', 'section', 'answer'])

export function makeClient(service) {
  const client = { lastHits: [] }

  client.placeholderId = function placeholderId(id) {
    const s = String(id || '').trim().replace(/^[`"']+|[`"']+$/g, '').toLowerCase()
    if (!s || PLACEHOLDER_IDS.has(s)) return true
    // A short bare word with no colon and no digits ("zzz", "test", "abc") is not a document id either.
    if (!s.includes(':') && !/[0-9]/.test(s) && s.length <= 5 && !/^nbk|^pmc/.test(s)) return true
    return false
  }

  async function callOnce(path, body, exec, timeoutMs) {
    const BASE = await service.waitReady(READY_WAIT_MS)
    const ctrl = new AbortController()
    const timer = setTimeout(() => ctrl.abort(new Error('timeout')), timeoutMs)
    const forward = () => ctrl.abort(new Error('cancelled'))
    if (exec?.signal) {
      if (exec.signal.aborted) forward()
      else exec.signal.addEventListener('abort', forward, { once: true })
    }
    try {
      let res
      try {
        res = await fetch(BASE + path, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify(body),
          signal: ctrl.signal,
        })
      } catch (err) {
        const e = new Error(`the medref reference service did not answer (${BASE}${path}). ` +
          `Do not invent a source; say the lookup failed. Underlying error: ${err?.message || err}`)
        e.retryable = true
        throw e
      }
      let data
      try {
        data = await res.json()
      } catch {
        const e = new Error(`the medref service returned a non-JSON answer (HTTP ${res.status})`)
        e.retryable = res.status >= 500
        throw e
      }
      if (!res.ok || data?.error) throw new Error(`medref: ${data?.error || 'HTTP ' + res.status}`)
      return data
    } finally {
      clearTimeout(timer)
      if (exec?.signal) exec.signal.removeEventListener('abort', forward)
    }
  }

  // When many sessions start at once, the first searches queue behind each other on the service and a
  // request can time out while queued.  One automatic retry after a short pause turns that into a slower
  // call.  A data error from the server (an unknown source, a missing document) is not retried: the same
  // call would fail the same way.
  client.call = async function call(path, body, exec, timeoutMs = 180000) {
    let lastErr
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        return await callOnce(path, body, exec, timeoutMs)
      } catch (err) {
        lastErr = err
        if (!err.retryable || exec?.signal?.aborted) throw err
        await new Promise(resolve => setTimeout(resolve, 2000 + 3000 * attempt))
      }
    }
    throw lastErr
  }

  return client
}

// ------------------------------------------------------------------ the service
function sha256File(path) {
  return new Promise((resolve, reject) => {
    const h = createHash('sha256')
    createReadStream(path).on('data', d => h.update(d)).on('error', reject).on('end', () => resolve(h.digest('hex')))
  })
}

function freePort() {
  return new Promise((resolve, reject) => {
    const srv = createServer()
    srv.unref()
    srv.on('error', reject)
    srv.listen(0, '127.0.0.1', () => {
      const { port } = srv.address()
      srv.close(() => resolve(port))
    })
  })
}

const sleep = ms => new Promise(r => setTimeout(r, ms))

export class MedrefService extends Service {
  static inject = ['subprocess']

  constructor(ctx, config = {}) {
    super(ctx, 'medref')
    this.config = config || {}
    this.sources = new Map()
    this.fragments = new Map()
    this.external = (process.env.MEDREF_URL || '').replace(/\/+$/, '')
    this.url = this.external
    this.status = this.external ? 'external' : 'starting'
    this.error = null
    this.proc = null
    this.timer = null
    this.generation = 0
    this.waiters = []
    this.client = makeClient(this)
    this.dataDir = this.config.dataDir || process.env.MEDREF_DATA ||
      join(process.env.DSH_HOME || join(homedir(), '.dsh'), 'med-e1')
    this.python = this.config.python || process.env.MEDREF_PYTHON || 'python3'
    this.disposed = false
    ctx.effect(() => () => { this.disposed = true; this.generation++; clearTimeout(this.timer); this.stop() })
  }

  log(...parts) {
    try {
      mkdirSync(join(this.dataDir, 'run'), { recursive: true })
      appendFileSync(join(this.dataDir, 'run', 'medref.log'), `${new Date().toISOString()} ${parts.join(' ')}\n`)
    } catch {}
  }

  // A plugin that unloads leaves the running service as it is (dsh unloads every plugin when it exits); the
  // next registration rebuilds the service from what is still registered.
  registerSource(spec) {
    this.sources.set(spec.id, spec)
    this.schedule()
    return () => { if (this.sources.get(spec.id) === spec) this.sources.delete(spec.id) }
  }

  registerFragment(spec) {
    this.fragments.set(spec.plugin, spec)
    this.schedule()
    return () => { if (this.fragments.get(spec.plugin) === spec) this.fragments.delete(spec.plugin) }
  }

  schedule() {
    if (this.external || this.disposed) return
    this.status = 'starting'
    clearTimeout(this.timer)
    this.timer = setTimeout(() => {
      const gen = ++this.generation
      this.sync(gen).catch(err => {
        if (gen !== this.generation) return
        this.status = 'failed'
        this.error = err
        this.log('failed:', err.message)
        for (const w of this.waiters.splice(0)) w.reject(err)
      })
    }, SETTLE_MS)
  }

  waitReady(timeoutMs) {
    if (this.status === 'ready' || this.status === 'external') return Promise.resolve(this.url)
    if (this.status === 'failed') {
      return Promise.reject(new Error(`the medref reference service could not start: ${this.error?.message}`))
    }
    return new Promise((resolve, reject) => {
      const w = { resolve, reject }
      const timer = setTimeout(() => {
        this.waiters = this.waiters.filter(x => x !== w)
        const e = new Error('the medref reference service is still starting (fetching its data or building its ' +
          'index); call the tool again in a minute.')
        e.retryable = false
        reject(e)
      }, timeoutMs)
      w.resolve = url => { clearTimeout(timer); resolve(url) }
      w.reject = err => { clearTimeout(timer); reject(err) }
      this.waiters.push(w)
    })
  }

  async stop() {
    const proc = this.proc
    this.proc = null
    if (this.status === 'ready') this.status = 'starting'
    if (!proc) return
    proc.terminate()
    try { await proc.waitForExit() } catch {}
  }

  // A pack's file: beside its plugin, in the data directory, or downloaded now and checked.
  async ensurePack(spec, gen) {
    const ext = spec.ext || '.sqlite'
    if (spec.file && existsSync(spec.file) && statSync(spec.file).size === spec.size) return realpathSync(spec.file)
    const dir = join(this.dataDir, 'blobs')
    const cached = join(dir, `${spec.sha256}${ext}`)
    if (existsSync(cached) && statSync(cached).size === spec.size) return cached
    mkdirSync(dir, { recursive: true })
    const endpoint = (process.env.HF_ENDPOINT || 'https://huggingface.co').replace(/\/+$/, '')
    const dataset = process.env.MEDREF_DATASET || 'med-e/med-e1'
    const url = `${endpoint}/datasets/${dataset}/resolve/main/blobs/${spec.sha256}${ext}`
    const headers = process.env.HF_TOKEN ? { authorization: `Bearer ${process.env.HF_TOKEN}` } : {}
    this.log(`downloading ${spec.id} (${(spec.size / 1e6).toFixed(1)} MB) from ${dataset}`)
    const res = await fetch(url, { headers, redirect: 'follow' })
    if (!res.ok) throw new Error(`the pack of ${spec.id} could not be downloaded (HTTP ${res.status} from ${dataset})`)
    const part = `${cached}.part`
    await pipeline(Readable.fromWeb(res.body), createWriteStream(part))
    if (gen !== this.generation) { rmSync(part, { force: true }); return null }
    const got = await sha256File(part)
    if (got !== spec.sha256 || statSync(part).size !== spec.size) {
      rmSync(part, { force: true })
      throw new Error(`the pack of ${spec.id} did not match its sha256`)
    }
    renameSync(part, cached)
    return cached
  }

  async run(argv, env) {
    const handle = this.ctx.subprocess.spawn({
      argv, cwd: join(HERE, 'server'), graceMs: 3000,
      stdio: { stdin: 'ignore', stdout: { maxBytes: 1 << 16 }, stderr: { maxBytes: 1 << 18 } },
      env: { PYTHONDONTWRITEBYTECODE: '1', ...env },
    })
    const out = await handle.done
    const tail = handle.collected.stderr?.readFrom(0).text || ''
    if (out.exitCode !== 0) throw new Error(`${argv.slice(1, 2).join(' ')} exited ${out.exitCode}: ${tail.slice(-800)}`)
  }

  // The full-text index of a set of packs, merged once and kept (the last few sets).
  async ensureIndex(packs, hashes) {
    const dir = join(this.dataDir, 'index')
    mkdirSync(dir, { recursive: true })
    const key = createHash('sha256').update(hashes.slice().sort().join('\n')).digest('hex').slice(0, 24)
    const out = join(dir, `${key}.sqlite`)
    if (existsSync(out)) return out
    this.log(`merging ${packs.length} pack(s) into the index ${key}`)
    await this.run([this.python, join(HERE, 'server', 'merge.py'), out, ...packs], {})
    const old = readdirSync(dir).filter(f => f.endsWith('.sqlite') && f !== `${key}.sqlite`)
      .map(f => ({ f, t: statSync(join(dir, f)).mtimeMs })).sort((a, b) => b.t - a.t)
    for (const { f } of old.slice(2)) rmSync(join(dir, f), { force: true })
    return out
  }

  async sync(gen) {
    await this.stop()
    const packs = []
    const hashes = []
    const env = {}
    const fragments = [...this.fragments.values()].map(f => ({ plugin: f.plugin, path: f.path }))
    for (const spec of [...this.sources.values()].sort((a, b) => a.id.localeCompare(b.id))) {
      if (spec.fragment) fragments.push({ plugin: spec.id, path: spec.fragment })
      if (!spec.sha256) continue
      let file
      try {
        file = await this.ensurePack(spec, gen)
      } catch (err) {
        this.log(`skipped ${spec.id}: ${err.message}`)
        continue
      }
      if (gen !== this.generation || !file) return
      if (spec.env) env[spec.env] = file
      else { packs.push(file); hashes.push(spec.sha256) }
    }
    const index = await this.ensureIndex(packs, hashes)
    if (gen !== this.generation) return
    const port = await freePort()
    const plan = join(this.dataDir, 'run', `plan-${port}.json`)
    mkdirSync(join(this.dataDir, 'run'), { recursive: true })
    writeFileSync(plan, JSON.stringify({ fragments }, null, 1))
    const passOn = {}
    for (const k of ['NCBI_API_KEY', 'OPENFDA_API_KEY', 'MEDREF_RAW']) if (process.env[k]) passOn[k] = process.env[k]
    const proc = this.ctx.subprocess.spawn({
      argv: [this.python, join(HERE, 'server', 'server.py'), plan], cwd: join(HERE, 'server'), graceMs: 3000,
      stdio: { stdin: 'ignore', stdout: { maxBytes: 1 << 16 }, stderr: { maxBytes: 1 << 18 } },
      env: { PYTHONDONTWRITEBYTECODE: '1', MEDREF_DB: index, MEDREF_PORT: String(port), ...env, ...passOn },
    })
    this.proc = proc
    const url = `http://127.0.0.1:${port}`
    let exited = false
    proc.done.then(() => { exited = true }, () => { exited = true })
    const deadline = Date.now() + START_TIMEOUT_MS
    while (true) {
      if (gen !== this.generation) return
      if (exited) {
        const tail = proc.collected.stderr?.readFrom(0).text || ''
        throw new Error(`the service exited at start: ${tail.slice(-800)}`)
      }
      try {
        const res = await fetch(`${url}/health`)
        if (res.ok) break
      } catch {}
      if (Date.now() > deadline) throw new Error('the service did not answer /health in time')
      await sleep(400)
    }
    this.url = url
    this.status = 'ready'
    this.error = null
    this.log(`ready at ${url}: ${hashes.length} index pack(s), ${fragments.length} part(s)`)
    for (const w of this.waiters.splice(0)) w.resolve(url)
  }
}

export function apply(ctx, config) {
  ctx.plugin(MedrefService, config)
}
