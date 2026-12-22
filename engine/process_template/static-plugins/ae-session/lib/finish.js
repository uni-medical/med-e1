/**
 * /finish, in a web task session: the person types it when the task is done. The session ends itself (exit code 0)
 * and the engine goes on to the task's verification.
 */
import { CommandDefinitionId } from '@deepseek-ai/dsh-commands/brand'

export const name = 'static_ae-session/finish'
export const inject = ['commands']

export function apply(ctx) {
  ctx.effect(function* () {
    yield ctx.commands.register({
      definitionId: CommandDefinitionId('static_ae-session/finish'),
      name: 'finish',
      description: 'The task is done: end this session',
      handler: () => {
        // (after the answer has gone out to the person's browser; dsh closes the session's log on SIGTERM and exits 0)
        setTimeout(() => process.kill(process.pid, 'SIGTERM'), 1500)
        return { kind: 'success', text: 'The session ends now.' }
      },
    })
  }, 'static_ae-session finish')
}
