# Architecture notes

The runtime is intentionally small. Each layer can be replaced without rewriting the others.

## Model client

`OpenAICompatClient` posts to `/v1/chat/completions` and `/v1/embeddings`. It accepts tool calls in the standard `tool_calls` field and can recover a JSON tool call printed in message text, which some local models still do.

## Loop

`AgentRuntime.run` is a bounded loop:

1. Send messages and the agent's tool specs.
2. If the model returns tool calls, execute them through `ToolRegistry`.
3. Append wrapped results and continue.
4. Stop on a text answer or `runtime.max_steps`.

## Delegation

`delegate` runs a specialist with a fresh message list. The specialist cannot see the coordinator's scratchpad, only the task string. That keeps context small for laptop models.

## Memory

SQLite stores typed rows and a packed float vector per memory. Recall is cosine similarity. `embeddings.backend: auto` tries the local embedding endpoint, then falls back to hashing so the stack still works before `nomic-embed-text` is pulled.

## Why approvals sit in the registry

Every tool call, including MCP and PowerShell, goes through `ToolRegistry.call`. That is the single place to enforce policy, wrap untrusted output, and record pending approvals.

## PowerShell

The `powershell` tool launches `pwsh -NoProfile -NonInteractive`. Inline commands can be wrapped with `ConvertTo-Json`. Scripts run with `-File`. The result is a JSON object with `ok`, `exit_code`, `stdout`, `stderr`, parsed `json`, `cwd`, and `timed_out`.
