/**
 * clinical-decision: the `clinical-decision` skill of med-e1, a stepwise way of working for one kind of medical task.
 *
 * The skill is skills/clinical-decision/SKILL.md with its step files beside it.  dsh finds skills in its own places, not in
 * the plugins a profile installs, so the plugin mounts a skill-filesystem provider on its own skills/ directory.
 */
import { fileURLToPath } from 'node:url'
import * as skillFs from '@deepseek-ai/dsh-skill-filesystem'

export const name = 'clinical-decision'

export function apply(ctx) {
  ctx.plugin(skillFs, {
    providerName: 'clinical-decision',
    includeDefaultRoots: false,
    customSkillDirs: [fileURLToPath(new URL('./skills', import.meta.url))],
  })
}
