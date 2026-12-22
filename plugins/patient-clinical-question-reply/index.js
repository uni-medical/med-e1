/**
 * patient-clinical-question-reply: the `patient-clinical-question-reply` skill of med-e1, a stepwise way of working for one kind of medical task.
 *
 * The skill is skills/patient-clinical-question-reply/SKILL.md with its step files beside it.  dsh finds skills in its own places, not in
 * the plugins a profile installs, so the plugin mounts a skill-filesystem provider on its own skills/ directory.
 */
import { fileURLToPath } from 'node:url'
import * as skillFs from '@deepseek-ai/dsh-skill-filesystem'

export const name = 'patient-clinical-question-reply'

export function apply(ctx) {
  ctx.plugin(skillFs, {
    providerName: 'patient-clinical-question-reply',
    includeDefaultRoots: false,
    customSkillDirs: [fileURLToPath(new URL('./skills', import.meta.url))],
  })
}
