/**
 * The proposers' structured tools: what has a fixed form is written by a tool, never by hand. A step proposer has
 * all three; the outer proposer has write_evolution_record alone, for its record of a change to the strategy
 * (bundles/evolve-proposer/evolutions/<run>/cycle-<k>/outer.md).
 *
 *   write_skill               <plugin>/skills/<name>/SKILL.md with a header dsh always loads (a header written by
 *                             hand that is not valid YAML makes the skill invisible to every session, with no
 *                             error anywhere)
 *   write_evolution_record    this step's record <plugin>/evolutions/<run>/<step>/proposer.md of every plugin the
 *                             commit changes, with the header the engine's gate checks
 *   request_raw_resource      asks a person for a raw resource: the engine writes the request into raw_resources,
 *                             marks the resource unusable and tells the person, at once
 *
 * They work on the proposer's working tree (facts.workdir, its clone of the plugins).
 */
import { execFileSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, renameSync, statSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'static_ae-session/proposer-tools'
export const inject = ['tools']

const KEBAB = /^[a-z0-9]+(?:-[a-z0-9]+)*$/
const MAX_DESCRIPTION = 1024
const text = { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] }

/** A string as a double-quoted YAML scalar (JSON's string syntax is YAML's; a few characters YAML refuses raw are escaped). */
export function quoted(s) {
  // eslint-disable-next-line no-control-regex
  return JSON.stringify(s).replace(/[\u007f-\u009f\u2028\u2029\ufeff]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'))
}

/** A plugin's directory relative to the tree: a name (medref), bundles/<name>, or an id (bundle-<name>). */
export function pluginRel(plugin) {
  const p = String(plugin ?? '').trim().replace(/^\/plugins\//, '').replace(/^\.\//, '').replace(/\/+$/, '')
  const rel = p.startsWith('bundle-') ? `bundles/${p.slice('bundle-'.length)}` : p
  if (!/^(bundles\/)?[a-z0-9]+(-[a-z0-9]+)*$/.test(rel) || rel === 'blobs' || rel === 'bundles') return undefined
  return rel
}

export const pluginId = (rel) => (rel.startsWith('bundles/') ? `bundle-${rel.slice('bundles/'.length)}` : rel)

/** The plugin directory a file of the tree belongs to (undefined: none). */
export function pluginOf(path) {
  const parts = path.split('/')
  if (parts.length >= 3 && parts[0] === 'bundles') return `bundles/${parts[1]}`
  if (parts.length >= 2 && parts[0] !== 'bundles' && parts[0] !== 'blobs' && !parts[0].startsWith('.')) return parts[0]
  return undefined
}

// ---------------------------------------------------------------- write_skill
export function skillFile(skill, description, body) {
  return `---\nname: ${skill}\ndescription: ${quoted(description)}\n---\n\n${body.trim()}\n`
}

export function writeSkill(root, args) {
  const rel = pluginRel(args.plugin)
  if (rel === undefined) throw new Error(`plugin: a plugin's name (\`medref\`, \`dataset-icd\`), not ${JSON.stringify(args.plugin)}`)
  const dir = join(root, rel)
  if (!existsSync(dir) || !statSync(dir).isDirectory()) {
    throw new Error(`there is no plugin ${rel} in ${root}: make the plugin first (its package.json and cordis.patch.yml), then its skills`)
  }
  const skill = String(args.name ?? '').trim()
  if (!KEBAB.test(skill)) throw new Error(`name: lowercase kebab-case (letters, digits, single hyphens), not ${JSON.stringify(args.name)}`)
  const description = String(args.description ?? '').split(/\s+/).filter(Boolean).join(' ')
  if (!description) throw new Error('description is empty: it is what a session reads to decide whether to load the skill')
  if (description.length > MAX_DESCRIPTION) throw new Error(`description has ${description.length} characters; at most ${MAX_DESCRIPTION}: say what the skill is for and when to load it; the rest belongs in the body`)
  const body = String(args.body ?? '')
  if (!body.trim()) throw new Error('body is empty')
  const target = join(dir, 'skills', skill)
  const file = join(target, 'SKILL.md')
  const replaced = existsSync(file)
  mkdirSync(target, { recursive: true })
  writeFileSync(file, skillFile(skill, description, body))
  return `${replaced ? 'Replaced' : 'Wrote'} ${rel}/skills/${skill}/SKILL.md (${body.trim().length} characters of instructions). \`ae-try ${rel}\` lists the skills a session will have.`
}

// ---------------------------------------------------------------- write_evolution_record
function git(root, ...args) {
  return execFileSync('git', ['-C', root, ...args], { encoding: 'utf8', timeout: 60000, maxBuffer: 64 << 20 })
}

/** The plugin directories the working tree changes against `base`, other than by evolution records. */
export function changedPlugins(root, base) {
  const paths = [
    ...git(root, 'diff', '--no-renames', '--name-only', '-z', base).split('\0'),
    ...git(root, 'ls-files', '-o', '--exclude-standard', '-z').split('\0'),
  ].filter(Boolean)
  const res = new Set()
  for (const p of paths) {
    const rel = pluginOf(p)
    if (rel !== undefined && !/^(bundles\/)?[^/]+\/evolutions\//.test(p)) res.add(rel)
  }
  return [...res].sort()
}

export function recordText({ time, sessionId, ids, base, summary, mods }) {
  const head = ['---', `time: ${quoted(time)}`, `proposer session id: ${quoted(sessionId)}`,
    `modified plugins: ${JSON.stringify(ids)}`, `commit_before: ${quoted(base)}`, '---']
  const body = ['# global summary', summary.trim(), '', '# local modifications']
  mods.forEach((m, i) => {
    body.push(`## modification ${i + 1}`, `1. modification: ${m.modification.trim()}`, `2. reasons & evidences: ${m.reasons_and_evidences.trim()}`, '')
  })
  return [...head, ...body].join('\n').trimEnd() + '\n'
}

export function writeRecords(root, facts, sessionId, args, now = new Date()) {
  const base = facts.commit_before
  const record = facts.record                       // evolutions/<run>/<step>/proposer.md
  if (!base || !record) throw new Error('this session has no step to record (the engine names it)')
  if (!sessionId) throw new Error('the session id is not known yet: call this tool after your first step')
  const summary = String(args.global_summary ?? '')
  if (!summary.trim()) throw new Error('global_summary is empty: say what this commit changes as a whole')
  const mods = Array.isArray(args.modifications) ? args.modifications : []
  if (!mods.length) throw new Error('modifications is empty: one entry for each thing you changed, with its reasons and evidence')
  const byPlugin = new Map()
  mods.forEach((m, i) => {
    const rel = pluginRel(m?.plugin)
    if (rel === undefined) throw new Error(`modifications[${i}].plugin: a plugin's name (\`medref\`, \`dataset-icd\`), not ${JSON.stringify(m?.plugin)}`)
    for (const k of ['modification', 'reasons_and_evidences']) {
      if (typeof m[k] !== 'string' || !m[k].trim()) throw new Error(`modifications[${i}].${k} is empty`)
    }
    byPlugin.set(rel, [...(byPlugin.get(rel) ?? []), m])
  })
  const changed = changedPlugins(root, base)
  const undescribed = changed.filter((rel) => !byPlugin.has(rel))
  if (undescribed.length) {
    throw new Error(`your working tree changes ${undescribed.map((r) => `\`${r}\``).join(', ')} and no modification names ${undescribed.length === 1 ? 'it' : 'them'}: every plugin a commit changes gets its record. Add modifications for ${undescribed.length === 1 ? 'it' : 'them'}, or take the change back.`)
  }
  const unchanged = [...byPlugin.keys()].filter((rel) => !changed.includes(rel))
  if (unchanged.length) {
    throw new Error(`modifications name ${unchanged.map((r) => `\`${r}\``).join(', ')}, which your working tree does not change: a record describes a change that is there. Make the change first, or drop the entry.`)
  }
  const ids = changed.map(pluginId)
  const time = now.toISOString().replace(/\.\d+Z$/, 'Z')
  const written = []
  for (const rel of changed) {
    const file = join(root, rel, record)
    mkdirSync(join(file, '..'), { recursive: true })
    writeFileSync(file, recordText({ time, sessionId, ids, base, summary, mods: byPlugin.get(rel) }))
    written.push(`${rel}/${record}`)
  }
  return `Wrote ${written.length} record(s): ${written.join(', ')}. They are part of your one commit: \`git add -A && git commit\` (after a later change: this tool again, then \`git commit --amend\`).`
}

// ---------------------------------------------------------------- request_raw_resource
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

export async function requestRawResource(dir, args, waitMs = 180000) {
  if (!dir || !existsSync(dir)) throw new Error('this session has no channel to the engine for requests')
  const request = {}
  for (const k of ['id', 'title', 'source', 'where', 'what_to_do', 'what_goes_in_files', 'purpose', 'license']) {
    if (args[k] !== undefined && args[k] !== null) request[k] = String(args[k])
  }
  if (Array.isArray(args.scripts) && args.scripts.length) request.scripts = args.scripts.map(String)
  if (args.keep_current === false) request.keep_current = false
  const id = randomUUID()
  const file = join(dir, `${id}.request.json`)
  writeFileSync(`${file}.tmp`, JSON.stringify({ kind: 'raw_resource', request }, null, 2) + '\n')
  renameSync(`${file}.tmp`, file)
  const answer = join(dir, `${id}.result.json`)
  const deadline = Date.now() + waitMs
  while (Date.now() < deadline) {
    if (existsSync(answer)) {
      let result
      try { result = JSON.parse(readFileSync(answer, 'utf8')) } catch { await sleep(200); continue }
      if (!result.ok) throw new Error(`the request was not made: ${result.error}`)
      if (result.kept) return `Asked. ${result.dir}/request_human.md is written and the person is told. The raw resource \`${result.id}\` stays 可用 with its current files until the person has put the new ones in; its note in /raw_resources/index.json says the request is open. A proposer of a later step takes the new files up. Go on with what does not depend on them.`
      return `Asked. ${result.dir}/request_human.md is written, the raw resource \`${result.id}\` is 不可用 in /raw_resources/index.json with the note "human 正在找", and the person is told. Nothing of it can be used until the person has put its files in and marked it 可用: a proposer of a later step takes it up then. Go on with what does not depend on it.`
    }
    await sleep(500)
  }
  throw new Error('the engine did not answer the request in time; it may still be made: look at /raw_resources/index.json before you ask again')
}

export const STRATEGY = 'bundles/evolve-proposer'

/** The outer proposer's record tool: its modifications are all of the strategy. */
function outerTools(ctx, root, facts, state) {
  ctx.tools.register(defineTool({
    name: 'write_evolution_record',
    description: "Write this cycle's record of your change to the strategy (bundles/evolve-proposer/evolutions/<run>/<cycle>/outer.md), with the header the engine checks. Call it when your changes are made and before you commit; call it again after a later change, then `git commit --amend`.",
    parameters: {
      global_summary: { type: 'string', required: true, description: 'What this commit changes in the strategy as a whole, in a few sentences.' },
      modifications: {
        type: 'array',
        required: true,
        description: 'One entry for each thing you changed.',
        items: {
          type: 'object',
          additionalProperties: false,
          properties: {
            modification: { type: 'string', required: true, description: 'What you changed: the sentences you added, changed or removed, and in which file.' },
            reasons_and_evidences: { type: 'string', required: true, description: 'Why, and on what it rests: which evolve steps (`step-<j>`) showed what, in which sessions, commits or records of the step proposers. Nothing of a validation task.' },
          },
        },
      },
    },
    output: text,
    async execute(args) {
      const mods = (Array.isArray(args.modifications) ? args.modifications : []).map((m) => ({ ...m, plugin: STRATEGY }))
      return writeRecords(root, facts, state.sessionId, { ...args, modifications: mods })
    },
  }))
}

export function apply(ctx, { role, facts, state }) {
  const root = facts.workdir ?? process.env.AE_WORKDIR ?? process.cwd()
  if (role === 'outer') return outerTools(ctx, root, facts, state)
  ctx.tools.register(defineTool({
    name: 'write_skill',
    description: 'Write a skill of a plugin in your working tree: <plugin>/skills/<name>/SKILL.md, with a header every session can load. Write skills with this tool, not by hand.',
    parameters: {
      plugin: { type: 'string', required: true, description: 'The plugin the skill belongs to, as its directory in your working tree: `medref`. It must exist.' },
      name: { type: 'string', required: true, description: "The skill's name, lowercase kebab-case: its directory's name, and what a session calls it by." },
      description: { type: 'string', required: true, description: 'What a session reads in its skill catalog to decide whether to load the skill: what it is for and when to use it, in one or two sentences.' },
      body: { type: 'string', required: true, description: 'The instructions (markdown), without a header.' },
    },
    output: text,
    async execute(args) { return writeSkill(root, args) },
  }))
  ctx.tools.register(defineTool({
    name: 'write_evolution_record',
    description: "Write this step's evolution record of every plugin your working tree changes (<plugin>/evolutions/<run>/<step>/proposer.md), with the header the engine checks. Call it when your changes are made and before you commit; call it again after a later change. Every changed plugin needs at least one modification.",
    parameters: {
      global_summary: { type: 'string', required: true, description: 'What this commit changes as a whole, in a few sentences.' },
      modifications: {
        type: 'array',
        required: true,
        description: 'One entry for each thing you changed.',
        items: {
          type: 'object',
          additionalProperties: false,
          properties: {
            plugin: { type: 'string', required: true, description: 'The plugin this modification is in: `medref`.' },
            modification: { type: 'string', required: true, description: 'What you changed in that plugin.' },
            reasons_and_evidences: { type: 'string', required: true, description: 'Why: your analysis and the evidence for it (which tasks of which steps showed what, earlier records, the history of use, the sources you took a fact from).' },
          },
        },
      },
    },
    output: text,
    async execute(args) { return writeRecords(root, facts, state.sessionId, args) },
  }))
  ctx.tools.register(defineTool({
    name: 'request_raw_resource',
    description: 'Ask the person for a raw resource: an original source you cannot or may not fetch yourself (anything behind a key, an account, an approval, a payment or a licence; any original file that is to be kept on disk). The engine writes the request at once and tells the person. One call a resource; an update of a resource you have is a new request under the same id.',
    parameters: {
      id: { type: 'string', required: true, description: 'The resource\'s id, lowercase kebab-case: what it is, not what it is for (`drugbank-full-database`, `ncbi-api-key`). The id of a resource that is 可用 asks for an update of it. A resource that is asked for already (its note is "human 正在找"), or whose note says it will not come, cannot be asked for again.' },
      title: { type: 'string', required: true, description: 'The request in a line: `DrugBank full database (XML)`.' },
      source: { type: 'string', required: true, description: 'Who publishes it: the organisation and the product.' },
      where: { type: 'string', required: true, description: 'Where the person gets it: the page or the office, with its address.' },
      what_to_do: { type: 'string', required: true, description: 'What exactly the person does, step by step: register, apply, buy, download, run the script you name. Never ask for a password.' },
      what_goes_in_files: { type: 'string', required: true, description: 'What the person hands over, file by file, as they got it: `the release archive as downloaded`, `a file that holds only the key`.' },
      purpose: { type: 'string', required: true, description: 'What the plugins will do with it.' },
      license: { type: 'string', description: 'Its licence or terms, as far as you know them.' },
      scripts: { type: 'array', items: { type: 'string' }, description: 'File names of scripts you wrote into your requests directory for the person to run (a download script, say). They are copied next to the request.' },
      keep_current: { type: 'boolean', description: 'Only for a resource that is 可用 now (an update). true, the default: its current files stay in use until the person has put the new ones in. false: it is 不可用 from now on, because its current files must not be used (they are wrong, its key no longer works).' },
    },
    output: text,
    async execute(args) { return requestRawResource(facts.requests ?? process.env.AE_REQUESTS, args) },
  }))
}
