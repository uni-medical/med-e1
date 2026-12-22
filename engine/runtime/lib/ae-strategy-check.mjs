// ae-strategy-check <prompts directory>: are the files of the step proposers' strategy templates that a step
// proposer's prompt can be made of? Each *.md is rendered with static_ae-session's own renderer and a step's facts;
// what is left of template syntax afterwards names a value that does not exist or a section that is not closed.
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const dir = process.argv[2]
const lib = process.env.AE_SESSION_LIB ?? '/static-plugins/ae-session/lib/prompt.js'
const { render, vars } = await import(lib)
const facts = {
  user: 'proposer', process: 'p', run: 'run-1', step: 'step-1', branch: 'run-1_cycle-1', cycle_steps: 3,
  commit_before: '0'.repeat(40), workdir: '/w', dsh_home: '/h', requests: '/r', step_dir: '/s',
  record: 'evolutions/run-1/step-1/proposer.md', tasks: [{ task: 'task-1', task_id: 'task_a_b', dir: '/s/task-1' }],
  services: [{ name: 'x_api', plugin: 'x' }], earlier: [], reward: 0.5,
}
let files = []
try { files = readdirSync(dir).filter((n) => n.endsWith('.md')).sort() } catch (e) {
  console.log(`${dir}: ${e.message}`)
  process.exit(1)
}
if (!files.length) {
  console.log('the strategy has no prompt file (prompts/*.md)')
  process.exit(1)
}
let bad = 0
for (const name of files) {
  const text = readFileSync(join(dir, name), 'utf8')
  for (const on of [true, false]) {
    const v = vars({ role: 'proposer', facts: on ? facts : { ...facts, tasks: [], services: [] } }, on ? 300 : 0, false)
    const left = [...new Set(render(text, v).match(/\{\{[#^/]?\w*\}\}/g) ?? [])]
    if (left.length) {
      console.log(`prompts/${name}: ${left.join(', ')}: a value that does not exist, or a section that is not closed (a prompt file is a template)`)
      bad++
      break
    }
  }
}
process.exit(bad ? 1 : 0)
