/**
 * ehr-clinical-note: the `ehr-clinical-note` skill of med-e1, a stepwise way of working for one kind of medical task.
 *
 * The skill is skills/ehr-clinical-note/SKILL.md with its step files beside it.  dsh finds skills in its own places, not in
 * the plugins a profile installs, so the plugin mounts a skill-filesystem provider on its own skills/ directory.
 */
import { fileURLToPath } from 'node:url'
import * as skillFs from '@deepseek-ai/dsh-skill-filesystem'

export const name = 'ehr-clinical-note'

export function apply(ctx) {
  ctx.plugin(skillFs, {
    providerName: 'ehr-clinical-note',
    includeDefaultRoots: false,
    customSkillDirs: [fileURLToPath(new URL('./skills', import.meta.url))],
  })
}
