/**
 * The system prompt sections this plugin adds, rendered once when the session starts (so they stay the same bytes
 * and the prompt cache holds):
 *
 *   order  name                  source
 *   2800   ae-role               <role>/prompt.md: the role's fixed part: its view, its rights, the rules
 *   2801   ae-plugins            proposer/plugins.md: what the engine requires of a plugin, as it is (proposer)
 *   2801   ae-templates          outer/templates.md: what a prompt file of the strategy is, as it is (outer)
 *   2810   ae-strategy/<file>    <bundles>/evolve-proposer/prompts/*.md, by name: a step proposer's strategy
 *
 * The strategy is the process's (bundles/evolve-proposer of its plugins; the outer proposer changes it): the engine
 * puts the prompt files of the step's checkpoint where a step proposer's session reads them. Any number of files; a
 * missing directory adds nothing. Every file but the two that are shown as they are is a template:
 *   {{name}}                     a value (vars() below)
 *   {{#name}}...{{/name}}        kept when `name` is set (a list: has items)
 *   {{^name}}...{{/name}}        kept when it is not
 */
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

export const name = 'static_ae-session/prompt'
export const inject = ['systemPrompt']

export const ROOT = new URL('../', import.meta.url).pathname

export function read(file, optional = false) {
  try { return readFileSync(file, 'utf8').trim() } catch (error) {
    if (!optional || error.code !== 'ENOENT') process.stderr.write(`static_ae-session: cannot read ${file}: ${error.message}\n`)
    return ''
  }
}

/** The .md files of a directory, by name; none when it does not exist. */
export function promptFiles(dir) {
  try {
    return readdirSync(dir, { withFileTypes: true }).filter((e) => e.isFile() && e.name.endsWith('.md'))
      .map((e) => e.name).sort().map((n) => join(dir, n))
  } catch { return [] }
}

const bullets = (items, fmt) => (items ?? []).map(fmt).join('\n')

/** The values a prompt file may use. A list is given as its rendered lines; `_on` says what is set. */
export function vars(config, maxSteps, web) {
  const f = config.facts ?? {}
  const services = f.services ?? []
  const own = f.task_services ?? []
  const allow = f.allow ?? []
  const native = f.native_tools ?? []
  const tasks = f.tasks ?? []
  const failed = f.failed ?? undefined
  const earlier = f.earlier ?? []          // the earlier steps that had this step's batch: [{step, dir, reward}]
  const share = (x) => (typeof x === 'number' ? x.toFixed(2) : 'unknown')
  const list = (items) => (items.length > 1 ? `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}` : items.join(''))
  const v = {
    role: config.role,
    user: f.user ?? '',
    home: f.home ?? (f.user ? `/home/${f.user}` : ''),
    workdir: f.workdir ?? '',
    dshHome: f.dsh_home ?? '',
    maxSteps: maxSteps > 0 ? String(maxSteps) : '',
    // task
    taskDir: f.task_dir ?? '/task',
    taskFile: f.task_file ?? '/task/TASK.md',
    allow: allow.join(', '),
    services: bullets(services, (s) => `  - \`${s.name}\` (of the plugin \`${s.plugin}\`)`),
    taskServices: bullets(own, (s) => `  - \`${s}\``),
    // proposer
    process: f.process ?? '', run: f.run ?? '', step: f.step ?? '', branch: f.branch ?? '',
    cycleSteps: f.cycle_steps ? String(f.cycle_steps) : '', cycle: f.cycle ?? '', cycleFacts: f.cycle_facts ?? '',
    commitBefore: f.commit_before ?? '', stepDir: f.step_dir ?? '', requests: f.requests ?? '', record: f.record ?? '',
    tasks: bullets(tasks, (t) => `- ${t.task}: \`${t.task_id}\` (its session: \`${t.dir}/\`)`),
    taskCount: String(tasks.length),
    earlierSteps: list(earlier.map((e) => e.step)),
    earlierDirs: list(earlier.map((e) => `\`${e.dir}/\``)),
    rewards: [...earlier.map((e) => `${share(e.reward)} in ${e.step}`), `${share(f.reward)} in this step`].join(', '),
    failedStatus: failed?.status ?? '',
    failedError: failed ? String(failed.error ?? '').split('\n').map((l) => `> ${l}`).join('\n') : '',
  }
  v._on = {
    web, headless: !web, maxSteps: maxSteps > 0,
    services: services.length > 0, taskServices: own.length > 0, allow: allow.length > 0,
    shell: native.includes('shell'), docker: allow.includes('docker'),
    tasks: tasks.length > 0, failed: Boolean(failed), failedCommitted: Boolean(failed?.committed),
    repeated: earlier.length > 0,
  }
  return v
}

/** Render a template (see the header). A section may hold sections of other names. */
export function render(text, v) {
  const on = (k) => (v._on && k in v._on ? Boolean(v._on[k]) : Boolean(v[k]) && v[k] !== 'false')
  const section = /\{\{([#^])(\w+)\}\}([\s\S]*?)\{\{\/\2\}\}/g
  let kept = text
  for (let i = 0; i < 8; i++) {           // a kept section's body is looked at again: the sections inside it
    const next = kept.replace(section, (m, kind, k, body) => ((kind === '#') === on(k) ? body : ''))
    if (next === kept) break
    kept = next
  }
  return kept.replace(/\{\{(\w+)\}\}/g, (m, k) => (k in v && k !== '_on' ? v[k] : m)).replace(/\n{3,}/g, '\n\n')
}

/** [name, order, file, optional, verbatim] of the role's sections, in order. A verbatim file is no template (it
 * shows template syntax to its reader). */
export function sections(config) {
  const role = config.role
  const res = [['ae-role', 2800, `${ROOT}${role}/prompt.md`, false, false]]
  if (role === 'outer') res.push(['ae-templates', 2801, `${ROOT}outer/templates.md`, false, true])
  if (role !== 'proposer') return res
  res.push(['ae-plugins', 2801, `${ROOT}proposer/plugins.md`, false, true])
  const dir = `${config.bundles || '/opt/ae-strategy'}/evolve-proposer/prompts`
  promptFiles(dir).forEach((f, i) => res.push([`ae-strategy/${f.slice(dir.length + 1)}`, 2810 + i, f, true, false]))
  return res
}

export function build(config, maxSteps, web) {
  const v = vars(config, maxSteps, web)
  const res = []
  for (const [name, order, file, optional, verbatim] of sections(config)) {
    const raw = read(file, optional)
    const text = verbatim ? raw : render(raw, v)
    if (text) res.push({ name, order, text })
  }
  return res
}

export function apply(ctx, { config, maxSteps, web }) {
  for (const s of build(config, maxSteps, web)) {
    ctx.systemPrompt.section({ name: s.name, order: s.order, text: s.text, interpolate: false })
  }
}
