/**
 * static_ae-session: what the engine adds to every session it starts. One plugin, one row (`static_ae-session`), three roles:
 *
 *   task      does one task, as the cluster user task-<x>
 *   proposer  the step proposer: after a step's tasks, changes the plugins from what their sessions show, as the
 *             cluster user proposer
 *   outer     the outer proposer: after a cycle's validation, changes the strategy the step proposers work by
 *
 * For a role: its system prompt (lib/prompt.js: the fixed part <role>/prompt.md; a step proposer's is followed by its
 * strategy, the prompt files the engine puts at <bundles>/evolve-proposer/prompts/), its step limit (lib/limits.js),
 * and the skills of the plugins installed in its profile (lib/skills.js). A task session whose task has an MCP
 * service of its own gets that service's tools (lib/mcp.js), a web task session /finish (lib/finish.js); a proposer
 * gets its structured tools (proposer/tools.js: the outer proposer the record tool alone). The line a role's prompt
 * opens with is <role>/persona.txt: the engine writes it into the session's patch.
 *
 * The whole configuration with its defaults is `Config` below; cordis.patch.yml shows the same. A patch replaces a
 * row's whole config, so these defaults fill in whatever one leaves out.
 */
import Schema from '@deepseek-ai/schemastery'
import * as skillFs from '@deepseek-ai/dsh-skill-filesystem'
import * as prompt from './lib/prompt.js'
import * as limits from './lib/limits.js'
import * as skills from './lib/skills.js'
import * as finish from './lib/finish.js'
import * as mcp from './lib/mcp.js'
import * as tools from './proposer/tools.js'

export const name = 'static_ae-session'

export const Config = Schema.object({
  role: Schema.union(['task', 'proposer', 'outer']).default('task'),
  facts: Schema.any().default({}).description('what the engine knows of the step: directories, services, the tasks of the step, ...'),
  bundles: Schema.string().default('/opt/ae-strategy').description("where a step proposer's strategy is: evolve-proposer/prompts/*.md"),
  task: Schema.object({
    profile: Schema.union(['headless', 'web']).default('headless').description("from the task's task.engine.yml"),
    headless: Schema.object({
      maxSteps: Schema.natural().default(300).description('model steps of a headless task session'),
    }),
    mcp: Schema.object({
      url: Schema.string().default('').description("the task's own MCP endpoint (one of its services, by its name: http://patient:8000/mcp); empty: none"),
      serverName: Schema.string().default('task').description('its tools are mcp__<serverName>__<tool>'),
      toolCallTimeoutMs: Schema.natural().default(600000),
    }),
  }),
  proposer: Schema.object({
    maxSteps: Schema.natural().default(300).description('model steps of a step proposer session'),
  }),
  outer: Schema.object({
    maxSteps: Schema.natural().default(300).description('model steps of an outer proposer session'),
  }),
})

export function apply(ctx, raw) {
  const config = Config(raw)
  const role = config.role
  const web = role === 'task' && config.task.profile === 'web'
  const maxSteps = role === 'proposer' ? config.proposer.maxSteps : role === 'outer' ? config.outer.maxSteps
    : (web ? 0 : config.task.headless.maxSteps)
  const state = { sessionId: undefined }            // the session's id, once its first step begins (limits.js)

  ctx.plugin(prompt, { config, maxSteps, web })
  ctx.plugin(limits, { role, maxSteps, facts: config.facts ?? {}, state })
  ctx.plugin(skills, { skillFs, profile: role })
  if (web) ctx.plugin(finish, {})
  if (role === 'task' && config.task.mcp.url) ctx.plugin(mcp, config.task.mcp)
  if (role === 'proposer' || role === 'outer') ctx.plugin(tools, { role, facts: config.facts ?? {}, state })
}
