/**
 * A task's own interactive tools (task.mcp): an MCP server, by streamable HTTP, that one of the task's own services
 * runs (a simulated patient, say), reached by that service's name: http://patient:8000/mcp. Its tools are
 * mcp__<serverName>__<tool>. The server may come up after the session starts: a failed first connection is retried.
 */
import * as mcpClient from '@deepseek-ai/dsh-mcp-client'

export const name = 'static_ae-session/task-mcp'

export function apply(ctx, config) {
  ctx.plugin(mcpClient, {
    transport: 'streamable-http',
    serverName: config.serverName ?? 'task',
    url: config.url,
    headers: {},
    toolCallTimeoutMs: config.toolCallTimeoutMs ?? 600000,
    failOnStartupError: false,
    reconnect: { enabled: true, initialDelayMs: 500, maxDelayMs: 30000, maxAttempts: 20 },
  })
}
