/**
 * A session's step limit, at `agent/pre-step`: a step past maxSteps is rejected, which ends the turn (a headless
 * session then exits). When a fifth of its steps is left the session is told once. A proposer is told its own
 * session id before its first step (its evolution records name it); a step proposer once more when three steps are
 * left and its branch still has no commit: only a commit is taken from it. (An outer proposer may end without one.)
 * Steps are counted from the durable session log. Subagents are neither limited nor told.
 */
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

export const name = 'static_ae-session/limits'

const counts = new WeakMap()
function steps(session) {
  const t = counts.get(session) ?? { seq: 0, steps: 0 }
  for (const e of session.snapshotEvents(t.seq)) if (e.type === 'step/start') t.steps++
  t.seq = session.seq
  counts.set(session, t)
  return t.steps
}

/** Whether a proposer's clone has its commit: HEAD is no longer the commit the engine recorded as its start. */
export function committed(clone) {
  try {
    const base = readFileSync(join(clone, '.git/ae-base'), 'utf8').trim()
    const head = execFileSync('git', ['-C', clone, 'rev-parse', 'HEAD'], { encoding: 'utf8', timeout: 10000 }).trim()
    return base !== '' && head !== base
  } catch {
    return false
  }
}

function reminder(text) {
  return { role: 'user', content: [{ type: 'text', text: `<system-reminder>\n${text}\n</system-reminder>` }], source: { kind: 'ae-limits' } }
}

export function apply(ctx, { role, maxSteps, facts, state }) {
  const seen = new WeakSet()
  const warned = new WeakSet()
  const lastWarned = new WeakSet()

  ctx.on('agent/pre-step', async ({ agent }, next) => {
    const session = agent.session
    if (session.header.parentSession !== undefined) return next()
    const notes = []
    if (!seen.has(session)) {
      seen.add(session)
      state.sessionId = String(session.id)
      if (role === 'proposer' || role === 'outer') {
        notes.push(reminder(`Your session id is ${session.id}. The write_evolution_record tool puts it into your records by itself.`))
      }
    }
    if (maxSteps > 0) {
      const n = steps(session)
      if (n >= maxSteps) {
        process.stderr.write(`static_ae-session: the step limit of ${maxSteps} is reached\n`)
        return { kind: 'reject' }
      }
      if (n >= 0.8 * maxSteps && !warned.has(session)) {
        warned.add(session)
        const left = `${Math.max(0, maxSteps - n)} of your ${maxSteps} model steps are left; then the session is stopped.`
        notes.push(reminder(role === 'proposer'
          ? `${left} Only a commit counts: commit what is sound now (git add -A && git commit), then use what is left to improve it with git commit --amend.`
          : role === 'outer'
            ? `${left} Only a commit counts: when you change the strategy, write the record and commit now (git add -A && git commit); git commit --amend changes the commit afterwards.`
            : `${left} Make sure what you deliver is complete and saved now.`))
      }
      if (role === 'proposer' && maxSteps >= 10 && n >= maxSteps - 3 && !lastWarned.has(session)) {
        lastWarned.add(session)
        if (facts.workdir && !committed(facts.workdir)) {
          notes.push(reminder(`${Math.max(0, maxSteps - n)} model steps are left and your branch has no commit: run \`git add -A && git commit -m "<summary>"\` in your next step, or nothing of this session is kept.`))
        }
      }
    }
    if (!notes.length) return next()
    const downstream = await next()
    return downstream.kind === 'enter' ? { ...downstream, messages: [...downstream.messages, ...notes] } : downstream
  })
}
