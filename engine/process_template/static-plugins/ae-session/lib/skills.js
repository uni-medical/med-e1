/**
 * The skills of every plugin installed in this session's profile: each installed package's skills/ directory becomes
 * a root of one dsh-skill-filesystem provider (`ae-plugins`). dsh by itself looks for skills in its own places, not
 * in the plugins a profile installs. The profile is $DSH_HOME/profiles/<role>: the engine makes it under that name.
 */
import { existsSync, readFileSync, realpathSync } from 'node:fs'
import { join } from 'node:path'

export const name = 'static_ae-session/skills'

export function skillDirs(dir) {
  const res = []
  try {
    const deps = JSON.parse(readFileSync(join(dir, 'package.json'), 'utf8')).dependencies ?? {}
    for (const pkg of Object.keys(deps).sort()) {
      try {
        const skills = join(realpathSync(join(dir, 'node_modules', pkg)), 'skills')
        if (existsSync(skills)) res.push(skills)
      } catch {}
    }
  } catch {}
  return res
}

export function apply(ctx, { skillFs, profile }) {
  const home = process.env.DSH_HOME ?? join(process.env.HOME ?? '/root', '.dsh')
  const dirs = skillDirs(join(home, 'profiles', profile))
  if (dirs.length) ctx.plugin(skillFs, { providerName: 'ae-plugins', includeDefaultRoots: false, customSkillDirs: dirs })
}
